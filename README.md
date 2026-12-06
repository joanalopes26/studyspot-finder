# Database Benchmark & Comparison (MySQL vs MongoDB)

**Bases de Dados Avançadas (BDA)** | **MEI — Ciências ULisboa**  
**Grupo 01**

---

## Pré-requisitos e Instalação

### 1. Requisitos de Software
- **Python 3.10+**
- **MySQL Server 8.0+** (com suporte para InnoDB e extensões espaciais `SRID 4326`)
- **MongoDB Server 6.0+** (configurado como **Replica Set** para permitir transações ACID multi-documento)

### 2. Dependências de Python
Instalar as bibliotecas necessárias através do `pip`:

```bash
pip install mysql-connector-python pymongo
```

---

## Configuração da Ligação
Antes de executar os scripts, garantir que os parâmetros de ligação coincidem com as credenciais do ambiente local:

- **MySQL (`MYSQL_CONFIG` nos scripts SQL):**
  ```python
  MYSQL_CONFIG = {
      "host": "localhost",
      "user": "root",
      "password": "PASSWORD",
      "database": "studyspot"
  }
  ```
- **MongoDB (`MONGO_URI` nos scripts MongoDB):**
  ```python
  MONGO_URI = "mongodb://localhost:27017"
  DB_NAME = "studyspot"
  ```

---

## Ordem de Execução do Código
Para reproduzir os resultados descritos no relatório, executar os scripts segundo a ordem indicada abaixo.

### **Passo 1: Criação das Bases de Dados e Esquemas (Goal 1)**
Cria as bases de dados, tabelas/coleções, restrições e validações de esquema.

- **MySQL:**
  ```bash
  python3 schema_mysql.sql
  ```
- **MongoDB:**
  ```bash
  python3 init_mongo_schema.py
  ```

---

### **Passo 2: Ingestão de Dados (Goal 2)**
Carrega o dataset filtrado do Yelp para os dois sistemas.

- **MySQL (Batch Ingestion):**
  ```bash
  python3 insert_mysql.py
  ```
- **MongoDB (`insert_many` em Lotes de 5000):**
  ```bash
  python3 load_mongo.py
  ```

---

### **Passo 3: Execução das Queries e Operações CRUD (Goal 3)**
Executa as 7 consultas (Q0 a Q6) e as operações de escrita (INSERT multi-entidade, UPDATE e DELETE).

- **MySQL:**
  ```bash
  python3 queries_sql.py
  ```
- **MongoDB:**
  ```bash
  python3 queries_mongo.py
  ```

---

### **Passo 4: Verificação da Consistência de Dados (Goal 3)**
Valida a integridade dos registos e contagens entre coleções/tabelas.

- **MySQL:**
  ```bash
  python3 verify_consistency_sql.py
  ```
- **MongoDB:**
  ```bash
  python3 verify_consistency.py
  ```

---

### **Passo 5: Testes de Concorrência e Transações ACID (Goal 3)**

#### **A) Teste de Concorrência Multi-Cliente (Lost Updates vs Locking / Atomic Ops):**
Compara a execução simultânea de 10 clientes sem controlo, com *Optimistic Locking* e com *Operações Atómicas*.

- **MySQL:**
  ```bash
  python3 multiple_clients_sql.py
  ```
- **MongoDB:**
  ```bash
  python3 multiple_clients_mongodb.py
  ```

#### **B) Teste de Transações Multi-Entidade (COMMIT vs ROLLBACK):**
Demonstra a execução bem-sucedida de transações em 3 entidades e a reversão atómica (*rollback*) perante violação de restrições (`CHECK` no MySQL / `JSON Schema` no Mongo).

- **MySQL:**
  ```bash
  python3 transactions_sql.py
  ```
- **MongoDB:**
  ```bash
  python3 transactions_mongodb.py
  ```

---

### **Passo 6: Benchmark de Otimização e Índices Secundários (Goal 4)**
Executa o teste comparativo de latência (5 iterações) entre a fase *Baseline* (apenas chaves primárias) e a fase *Otimizada* (5 índices secundários + refatoração de queries), calculando a ocupação em disco e a penalização de escrita.

- **MySQL:**
  ```bash
  python3 benchmark_goal4_sql.py
  ```
- **MongoDB:**
  ```bash
  python3 benchmark_goal4.py
  ```

---

## Estrutura dos Ficheiros do Projeto

```
.
├── README.md                     # Instruções de configuração e execução
├── Project_G01.pdf               # Relatório técnico final (Goals 1 a 4)
│
├── sql/
│   ├── schema_mysql.sql           # Definição do esquema relacional MySQL
│   ├── insert_mysql.py            # Ingestão de dados em lote no MySQL
│   ├── queries_sql.py             # Queries Q0-Q6 e CRUD no MySQL
│   ├── verify_consistency_sql.py  # Validação de integridade no MySQL
│   ├── multiple_clients_sql.py    # Teste de controlo de concorrência no MySQL
│   ├── transactions_sql.py        # Transações ACID e Rollback no MySQL
│   └── benchmark_goal4_sql.py     # Benchmark do Goal 4 no MySQL
│
└── mongoDB/
    ├── mongo/
    │   ├── init_mongo_schema.py         # Inicialização e validação JSON Schema no MongoDB
    │   ├── load_mongo.py                # Ingestão de documentos em lote no MongoDB
    │   ├── queries_mongo.py             # Queries Q0-Q6 e CRUD no MongoDB
    │   ├── verify_consistency.py        # Validação de integridade no MongoDB
    │   ├── multiple_clients_mongodb.py  # Teste de concorrência (Lost Update, CAS, $inc)
    │   ├── transactions_mongodb.py      # Transações multi-documento e Rollback no MongoDB
    │   └── benchmark_goal4.py           # Benchmark do Goal 4 no MongoDB
    │
    └── mongoDB_schema/
        └── mongo_schema.js   # JSON Schema do MongoDB

```

---

## Notas Importantes de Execução

1. **MongoDB Replica Set:** Para executar o script `transactions_mongodb.py`, o servidor MongoDB **tem obrigatoriamente de estar a correr como um Replica Set** (ex: `mongod --replSet rs0`). Caso contrário, o driver PyMongo lançará um erro a indicar que as transações multi-documento não são suportadas em instâncias *standalone*.
2. **Início Limpo do Benchmark (Goal 4):** Os scripts `benchmark_goal4_sql.py` e `benchmark_goal4.py` automatizam o ciclo completo de remoção/criação de índices para garantir medições fiáveis. Recomenda-se executar estes scripts num ambiente sem outros acessos concorrentes à base de dados.