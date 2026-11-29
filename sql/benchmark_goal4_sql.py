"""

1. FASE BASELINE (SEM ÍNDICES SECUNDÁRIOS):
   - Remove todos os índices secundários no MySQL (mantém PRIMARY KEY e SPATIAL).
   - Mede o espaço em disco ocupado pelos índices (INDEX_LENGTH em INFORMATION_SCHEMA.TABLES).
   - Extrai o plano de execução (EXPLAIN) para as queries chave (Q2 e Q3).
   - Executa 5 iterações de cada query (Q0 a Q6) e operações CRUD, calculando a média.

2. FASE PÓS-OTIMIZAÇÃO (COM ÍNDICES SECUNDÁRIOS):
   - Cria os índices propostos no MySQL:
       Q2: idx_amenities_wifi
           ON Business_Amenities(wifi)
       Q3: idx_business_city_stars_reviews
           ON Business(city, stars DESC, review_count DESC)
       Q4, Q6:
           idx_review_business_id
               ON Review(business_id)
           idx_review_business_date
               ON Review(business_id, review_date ASC)
       Q5: idx_review_user_date
           ON Review(user_id, review_date DESC)
   - Mede o novo espaço em disco ocupado pelos índices.
   - Extrai o novo plano de execução (EXPLAIN), comprovando a transição
     de 'ALL' para 'ref'/'range'.
   - Executa 5 iterações de cada query e operações CRUD, calculando a média.

3. RELATÓRIO FINAL:
   - Apresenta uma tabela comparativa com:
       * Tempos Baseline vs Otimizado (ms)
       * Variação percentual (%)
   - Ganho nas leituras vs Custo nas escritas.
   - Comparação de Query Plans (EXPLAIN).
   - Comparação de Armazenamento em Disco (KB).
   - Guarda em 'goal4_mysql_results.txt'.

"""

import sys
import time
import mysql.connector

from queries_sql import (
    get_db,
    query_0_count_venues,
    query_1_spatial,
    query_2_free_wifi,
    query_3_top10_zone,
    query_4_outlets_pct,
    query_5_user_history,
    query_6_venue_trend,
    crud_insert_multi_entity,
    crud_update_venue_amenities,
    crud_delete_multi_entity
)

N_ITERACOES = 5

PROPOSED_INDEXES = [
    ("idx_amenities_wifi", "CREATE INDEX idx_amenities_wifi ON Business_Amenities(wifi)"),
    ("idx_business_city_stars_reviews", "CREATE INDEX idx_business_city_stars_reviews ON Business(city, stars DESC, review_count DESC)"),
    ("idx_review_business_id", "CREATE INDEX idx_review_business_id ON Review(business_id)"),
    ("idx_review_user_date", "CREATE INDEX idx_review_user_date ON Review(user_id, review_date DESC)"),
    ("idx_review_business_date", "CREATE INDEX idx_review_business_date ON Review(business_id, review_date ASC)")
]

def drop_secondary_indexes(cnx, cursor):
    """Remove índices secundários mantendo apenas PRIMARY KEY e SPATIAL."""

    print("\n--- A remover índices secundários para teste BASELINE ---")
    cursor.execute("SET FOREIGN_KEY_CHECKS = 0")

    tables = ["Business_Amenities", "Business", "Review"]
    for table in tables:
        cursor.execute(f"SHOW INDEX FROM {table}")
        indexes = cursor.fetchall()
        seen = set()
        for idx in indexes:
            idx_name = idx["Key_name"]
            idx_type = idx.get("Index_type", "")
            if idx_name != "PRIMARY" and idx_type != "SPATIAL" and idx_name not in seen:
                seen.add(idx_name)
                try:
                    cursor.execute(f"DROP INDEX `{idx_name}` ON `{table}`")
                    print(f" [{table}] Removido índice: {idx_name}")
                except Exception as e:
                    print(f" [{table}] Aviso ao remover {idx_name}: {e}")

    cursor.execute("SET FOREIGN_KEY_CHECKS = 1")
    print(" Índices secundários removidos com sucesso.")

def create_proposed_indexes(cnx, cursor):
    print("\n--- A criar índices secundários para o teste PÓS-OTIMIZAÇÃO ---")
    for idx_name, create_sql in PROPOSED_INDEXES:
        try:
            cursor.execute(create_sql)
            print(f" Criado índice: {idx_name}")
        except Exception as e:
            print(f" Aviso ao criar {idx_name}: {e}")
    print(" Índices propostos criados com sucesso.")

def get_index_storage_kb(cursor):
    """Obtém métricas de espaço em disco (KB) das tabelas e índices."""
    # Desativa a cache de estatísticas do MySQL 8.0 para forçar leitura real do disco:
    cursor.execute("SET SESSION information_schema_stats_expiry = 0")
    cursor.execute("ANALYZE TABLE Business, Review, Business_Amenities, User")
    cursor.fetchall()

    cursor.execute("""
        SELECT TABLE_NAME, ROUND(INDEX_LENGTH / 1024, 2) AS index_kb
        FROM INFORMATION_SCHEMA.TABLES
        WHERE TABLE_SCHEMA = 'studyspot'
    """)
    rows = cursor.fetchall()
    stats = {row["TABLE_NAME"].lower(): float(row["index_kb"] or 0) for row in rows}
    stats["total_kb"] = sum(v for k, v in stats.items() if k != "total_kb")
    return stats

def extract_explain_plans(cursor):
    """Extrai planos de execução usando explain para Q2 e Q3."""

    plans = {}

    # Explain Q2: Free Wi-Fi em Santa Barbara
    cursor.execute("""
        EXPLAIN SELECT b.business_id, b.name, b.address, b.city, a.wifi, a.noise_level, b.stars
        FROM Business b
        JOIN Business_Amenities a ON b.business_id = a.business_id
        WHERE a.wifi = 'free' AND b.city = 'Santa Barbara'
    """)
    plans["q2"] = cursor.fetchall()

    # Explain Q3: Top 10 por Zona
    cursor.execute("""
        EXPLAIN SELECT business_id, name, address, city, stars, review_count
        FROM Business
        WHERE city = 'Santa Barbara' AND stars IS NOT NULL
        ORDER BY stars DESC, review_count DESC
        LIMIT 10
    """)
    plans["q3"] = cursor.fetchall()

    return plans

def run_benchmark_cycle(cnx, cursor):
    """Executa todas as operações N_ITERACOES vezes e calcula a média de latência (ms)."""

    tempos = {
        "Q0": [], "Q1": [], "Q2": [], "Q3": [], "Q4": [], "Q5": [], "Q6": [],
        "INSERT": [], "UPDATE": [], "DELETE": []
    }

    cursor.execute("SELECT user_id FROM User ORDER BY review_count DESC LIMIT 1")
    u_row = cursor.fetchone()
    uid = u_row["user_id"] if u_row else None

    cursor.execute("SELECT business_id FROM Business ORDER BY review_count DESC LIMIT 1")
    v_row = cursor.fetchone()
    vid = v_row["business_id"] if v_row else None

    print(f" A executar {N_ITERACOES} iterações para cálculo de médias...")

    for _ in range(N_ITERACOES):
        # Q0
        _, t0 = query_0_count_venues(cursor)
        tempos["Q0"].append(t0)

        # Q1
        _, t1 = query_1_spatial(cursor)
        tempos["Q1"].append(t1)

        # Q2
        _, t2 = query_2_free_wifi(cursor)
        tempos["Q2"].append(t2)

        # Q3
        _, t3 = query_3_top10_zone(cursor)
        tempos["Q3"].append(t3)

        # Q4
        _, t4 = query_4_outlets_pct(cursor)
        tempos["Q4"].append(t4)

        # Q5
        _, t5, _ = query_5_user_history(cursor, user_id=uid)
        tempos["Q5"].append(t5)

        # Q6
        _, t6, _, _ = query_6_venue_trend(cursor, venue_id=vid)
        tempos["Q6"].append(t6)

        # INSERT
        new_uid, new_vid, new_rid, t_ins = crud_insert_multi_entity(cnx, cursor)
        tempos["INSERT"].append(t_ins)

        # UPDATE
        mod_count, t_upd = crud_update_venue_amenities(cnx, cursor, new_vid)
        tempos["UPDATE"].append(t_upd)

        # DELETE
        t_del = crud_delete_multi_entity(cnx, cursor, new_uid, new_vid, new_rid)
        tempos["DELETE"].append(t_del)

    return {k: sum(v) / len(v) for k, v in tempos.items()}

def main():
    print("=" * 75)
    print(" GOAL 4 - BENCHMARK & QUERY OPTIMISATION (MYSQL)")
    print("=" * 75)

    try:
        cnx, cursor = get_db()
        print(" Ligação ao MySQL estabelecida com sucesso.")
    except Exception as e:
        print(f" Erro ao ligar ao MySQL: {e}")
        return

    # 1. BASELINE
    drop_secondary_indexes(cnx, cursor)
    storage_before = get_index_storage_kb(cursor)
    plans_before = extract_explain_plans(cursor)
    medias_before = run_benchmark_cycle(cnx, cursor)

    # 2. PÓS-OTIMIZAÇÃO
    create_proposed_indexes(cnx, cursor)
    storage_after = get_index_storage_kb(cursor)
    plans_after = extract_explain_plans(cursor)
    medias_after = run_benchmark_cycle(cnx, cursor)

    # 3. TABELA COMPARATIVA
    output_lines = []
    output_lines.append("\n" + "=" * 75)
    output_lines.append(" TABELA COMPARATIVA DE DESEMPENHO (GOAL 4 - MYSQL)")
    output_lines.append("=" * 75)
    output_lines.append(f"{'Operação / Query':<25} | {'Baseline (ms)':<14} | {'Otimizado (ms)':<14} | {'Variação':<12}")
    output_lines.append("=" * 75)

    nomes = {
        "Q0": "Q0: Contagem Total",
        "Q1": "Q1: Espacial (<1km)",
        "Q2": "Q2: Free Wi-Fi",
        "Q3": "Q3: Top 10 Ranking",
        "Q4": "Q4: Outlets % (Aggr)",
        "Q5": "Q5: User History",
        "Q6": "Q6: Tendência Temporal",
        "INSERT": "CRUD: Insert Multi",
        "UPDATE": "CRUD: Update Amenities",
        "DELETE": "CRUD: Delete Multi"
    }

    for op in ["Q0", "Q1", "Q2", "Q3", "Q4", "Q5", "Q6", "INSERT", "UPDATE", "DELETE"]:
        t_b = medias_before[op]
        t_a = medias_after[op]
        diff = ((t_a - t_b) / t_b) * 100 if t_b > 0 else 0
        output_lines.append(f"{nomes[op]:<25} | {t_b:>11.2f} ms | {t_a:>11.2f} ms | {diff:>+11.1f}%")

    output_lines.append("=" * 75)
    output_lines.append("\n" + "=" * 75)
    output_lines.append(" ANÁLISE DOS QUERY PLANS (EXPLAIN MYSQL)")
    output_lines.append("=" * 75)

    output_lines.append(" Q2 - Free Wi-Fi em Santa Barbara (Baseline):")
    if plans_before["q2"] and plans_after["q2"]:
        p_b = plans_before["q2"][0]
        p_a = plans_after["q2"][0]
        output_lines.append(f" - Baseline: Tabela: {p_b.get('table')} | Tipo: {p_b.get('type')} | Linhas Examinadas: {p_b.get('rows')} | Extra: {p_b.get('Extra')}")
        output_lines.append(f" - Otimizado: Tabela: {p_a.get('table')} | Tipo: {p_a.get('type')} | Key: {p_a.get('key')} | Linhas Examinadas: {p_a.get('rows')}")

    output_lines.append("\nQ3 (Top 10 Ranking):")
    if plans_before["q3"] and plans_after["q3"]:
        p_b = plans_before["q3"][0]
        p_a = plans_after["q3"][0]
        output_lines.append(f" - Baseline: Tipo: {p_b.get('type')} | Linhas Examinadas: {p_b.get('rows')} | Extra: {p_b.get('Extra')}")
        output_lines.append(f" - Otimizado: Tipo: {p_a.get('type')} | Key: {p_a.get('key')} | Linhas Examinadas: {p_a.get('rows')} | Extra: {p_a.get('Extra')}")

    output_lines.append("\n" + "=" * 75)
    output_lines.append(" IMPACTO NO ARMAZENAMENTO EM DISCO (STORAGE OVERHEAD - MYSQL)")
    output_lines.append("=" * 75)
    output_lines.append(f"Tamanho dos Índices (Business): {storage_before.get('business', 0):.1f} KB --> {storage_after.get('business', 0):.1f} KB")
    output_lines.append(f"Tamanho dos Índices (Review): {storage_before.get('review', 0):.1f} KB --> {storage_after.get('review', 0):.1f} KB")
    output_lines.append(f"Tamanho dos Índices (Business_Amenities): {storage_before.get('business_amenities', 0):.1f} KB --> {storage_after.get('business_amenities', 0):.1f} KB")
    output_lines.append(f"Tamanho Total de Índices (MySQL): {storage_before['total_kb']:.1f} KB --> {storage_after['total_kb']:.1f} KB")
    output_lines.append("=" * 75)

    relatorio_txt = "\n".join(output_lines)
    print(relatorio_txt)

    output_file = "sql/goal4_sql_results.txt"
    try:
        with open(output_file, "w", encoding="utf-8") as f:
            f.write(relatorio_txt)
        print(f"\n Resultados gravados com sucesso em '{output_file}'.")
    except Exception as e:
        print(f" Não foi possível gravar o ficheiro: {e}")

    cursor.close()
    cnx.close()

if __name__ == "__main__":
    main()

     