import os

report_content = """---

**Faculty of Sciences, University of Lisbon (Ciências ULisboa)**  
**Department of Computer Science (DI)**  
---

Master's Degree in Computer Science Engineering (MEI)  
Course Unit: Advanced Databases (BDA)

# **Project**

Comparative Study of MySQL and MongoDB

Joana Lopes (60235)  
Daniela Cafum (68059)  
Gonçalo Charneca (68063)  
Robert Sbircea (68118)

Group: 01

---

Lecturer Márcia Barros  
---

November 23, 2026

## **Table of Contents**

[**Goal 1 — Selection of the Dataset and Database Design**](#goal-1-—-selection-of-the-dataset-and-database-design)  
[1.1. Selection of the Dataset](#1.1.-selection-of-the-dataset)  
[1.2. Application context](#1.2.-application-context)  
[1.3. Relational Schema for MySQL](#1.3.-relational-schema-for-mysql)  
[1.4. Document Schema for MongoDB](#1.4.-document-schema-for-mongodb)  
[**Goal 2 — Database Implementation and Data Ingestion**](#goal-2-—-database-implementation-and-data-ingestion)  
[2.1. Implementation of MySQL Database](#2.1.-implementation-of-mysql-database)  
[2.2. Implementation of MongoDB Database](#2.2.-implementation-of-mongodb-database)  
[2.3. Data Consistency Verification and Ingestion Performance](#2.3.-data-consistency-verification-and-ingestion-performance)  
[**Goal 3 — Queries, Updates and Transactions**](#goal-3-—-queries,-updates-and-transactions)  
[3.1. Query Workload & Latency Benchmark](#3.1.-query-workload-&-latency-benchmark)  
[3.2. CRUD Modifications & Concurrency Control](#3.2.-crud-modifications-&-concurrency-control)  
[**Goal 4 — Benchmark and Query Optimization**](#goal-4-—-benchmark-and-query-optimization)  
[4.1. Optimization Strategies & Benchmark Analysis](#4.1.-optimization-strategies-&-benchmark-analysis)  
[4.2. Storage Overhead and Index Trade-offs](#4.2.-storage-overhead-and-index-trade-offs)  
[**References**](#references)

---

## **Goal 1 — Selection of the Dataset and Database Design** {#goal-1-—-selection-of-the-dataset-and-database-design}

The objective of this phase is to model and conceptualize a representative dataset to evaluate trade-offs between a relational model (**MySQL**) and a document-oriented model (**MongoDB**).

### **1.1. Selection of the Dataset** {#1.1.-selection-of-the-dataset}

A subset of Yelp’s Open Dataset was extracted and filtered for study-friendly venues (*Cafes, Coffee & Tea, Bakeries, Roasteries*) in the US with at least 30 reviews. High-cardinality attributes (`friends`) and orphan records were eliminated.

| Entity | Extracted Records | Filtering Criteria & Derived Attributes |
| :--- | :---: | :--- |
| **Businesses (Venues)** | **4,832** | Study categories, valid GPS coordinates, 4,159 with Wi-Fi, 3,035 with noise level metadata. |
| **Reviews** | **100,000** | Random sample (fixed seed); outlet/pastry mentions parsed via keyword regex. |
| **Users** | **79,874** | Active users referencing sampled reviews (referential integrity preserved). |

### **1.2. Application context** {#1.2.-application-context}

**"StudySpot Finder"** is a location-based recommendation service helping students and remote workers find study spaces based on Wi-Fi, noise, power outlets, and proximity. The workload evaluates four core database patterns:
* **Spatial & Filtered Search:** Finding open, quiet venues with free Wi-Fi within a 1 km radius.
* **Analytical Summaries:** Computing top-rated venues by city and aggregating user review metrics.
* **Multi-Entity Retrieval:** Fetching venue details alongside review snippets and author profiles.
* **Atomic Modifications:** Registering new reviews while updating venue star ratings and counters.

### **1.3. Relational Schema for MySQL** {#1.3.-relational-schema-for-mysql}

The relational schema comprises **six normalized tables** (Figure 1). *Business*, *Review*, and *User* are primary entities. The N:M category relationship is resolved via *Business_Category*, while *Business_Amenities* holds operational attributes (Wi-Fi, noise, outlets) in a 1:1 relationship to handle optional data without sparse columns. Coordinates are stored as WGS 84 geometries (`POINT SRID 4326`) with a `SPATIAL INDEX`.

![Figure 1. ER diagram of the MySQL schema](scratch/docs/ER.drawio.png)

### **1.4. Document Schema for MongoDB** {#1.4.-document-schema-for-mongodb}

The MongoDB schema combines **embedding** and **referencing** across three collections to optimize read queries while preventing unbounded document growth (Subset Pattern).

| Collection | Component / Field | Modeling Pattern | Design Justification & Rationale |
| :--- | :--- | :---: | :--- |
| **`venues`** | `location` | **Embedded (GeoJSON)** | `{type: "Point", coordinates: [lng, lat]}` for `2dsphere` spatial indexing. |
| | `categories`, `amenities` | **Embedded Subdoc/Array** | Direct read of attributes (*wifi, noise, outlets*) without relational joins. |
| | `recent_reviews` | **Embedded (Subset Pattern)** | Stores up to 10 recent review snippets (<= 200 chars) for fast single-read venue pages. |
| **`reviews`** | Complete text, metrics | **Referenced Collection** | Avoids document size bloat; links via `venue_id` and `user_id`. |
| **`users`** | Profile & history | **Referenced Collection** | Independent entity avoiding duplication across multi-venue reviews. |

Strict **JSON Schema Validation** (`validationLevel: "strict"`, `validationAction: "error"`) enforces database-level integrity: mandatory fields (`_id`, `name`, `city`, `location`, `stars`), rating ranges [1, 5], coordinates [-180, 180], and enums for `wifi` and `noise_level`.

---

## **Goal 2 — Database Implementation and Data Ingestion** {#goal-2-—-database-implementation-and-data-ingestion}

This section details the initialization, automated ingestion, and consistency verification across MySQL and MongoDB, populating both engines with the exact same curated dataset (100,000 reviews, 4,832 venues, 79,874 users) to evaluate loading throughput and storage overhead.

### **2.1. Implementation of MySQL Database** {#2.1.-implementation-of-mysql-database}

The relational database (`studyspot`) was instantiated with 6 normalized tables enforcing foreign keys (`ON DELETE CASCADE` for reviews/amenities, `RESTRICT` for categories), domain `CHECK` constraints on ratings, and spatial indexing. Data ingestion was executed via `mysql.connector` using sequential batch operations: (1) 79,874 users; (2) 4,832 businesses with `ST_GeomFromText`; (3) category parsing and junction linking; (4) amenities extraction; and (5) 100,000 reviews with regex keyword parsing.

### **2.2. Implementation of MongoDB Database** {#2.2.-implementation-of-mongodb-database}

The document database (`studyspot`) was initialized with JSON Schema validation and a `2dsphere` spatial index on `venues.location`. Ingestion leveraged **PyMongo** bulk writes (`insert_many(ordered=False)` in batches of 5,000):

| Collection | Records Loaded | Ingestion Strategy & Document Construction |
| :--- | :---: | :--- |
| **`users`** | **79,874** | Yelp IDs mapped directly to string `_id` values with profile counters. |
| **`reviews`** | **100,000** | Full review text, engagement metrics, and regex-derived flags (*wifi, outlets, pastries*). |
| **`venues`** | **4,832** | Embedded GeoJSON `Point`, category arrays, amenities subdocument (*wifi, noise, outlets*), and the **Subset Pattern** (up to 10 recent review snippets <= 200 chars). |

### **2.3. Data Consistency Verification and Ingestion Performance** {#2.3.-data-consistency-verification-and-ingestion-performance}

Automated verification confirmed 100% record parity (0 orphan records) and identical rating distributions across both engines.

| Entity / Table | MySQL Ingestion Time | MongoDB Ingestion Time | Ingestion Speedup & Structural Observation |
| :--- | :---: | :---: | :--- |
| **Users** | 1.99 s | 1.10 s | MongoDB 1.8x faster |
| **Businesses / Venues** | 1.52 s | 0.24 s | MongoDB 6.3x faster (document pre-assembly) |
| **Categories** | 0.54 s | 0.52 s | Parity (string parsing overhead dominates) |
| **Amenities and Reviews** | 12.10 s | 1.27 s | MongoDB 9.5x faster (bulk writes without foreign key checks) |
| **Total Ingestion Time** | **16.20 s** | **2.03 s** | **MongoDB is ~8x faster overall** |

---

## **Goal 3 — Queries, Updates and Transactions** {#goal-3-—-queries,-updates-and-transactions}

To evaluate query flexibility, operational latency, and concurrency handling, we implemented seven representative queries (Q0–Q6), multi-entity CRUD operations, and transaction controls across both database engines.

### **3.1. Query Workload & Latency Benchmark** {#3.1.-query-workload-&-latency-benchmark}

Table 1 consolidates query specifications, implementation strategies, and empirical response times measured with `time.perf_counter()`.

| Q# | Project Requirement & Scope | MySQL Strategy & Latency | MongoDB Strategy & Latency | Architectural Takeaway |
| :---: | :--- | :--- | :--- | :--- |
| **Q0** | Simple Count (4,832 venues) | `SELECT COUNT(*)` (3.20 ms) | `count_documents({})` (4.54 ms) | Baseline metadata scan on primary tables/collections. |
| **Q1** | Spatial Proximity (< 1 km) | `ST_Distance_Sphere` (4.80 ms) | `$near` with `2dsphere` (4.47 ms) | Both engines leverage specialized spatial indexes. |
| **Q2** | Free Wi-Fi Filter (94 venues) | `Business` JOIN `Amenities` (6.50 ms) | `find({"amenities.wifi": "free"})` (3.15 ms) | **Mongo 2x faster**: eliminates JOIN via embedded subdocument. |
| **Q3** | Top-N in Zone (10 venues) | `WHERE city ORDER BY stars` (3.10 ms) | `find().sort().limit(10)` (1.84 ms) | **Mongo 1.7x faster**: B-tree index returns presorted stream. |
| **Q4** | Aggregation % Outlets (386 cities) | `Review` JOIN `Business` (8,240.00 ms) | `$lookup` reviews -> venues (7,776.56 ms) | Cross-entity analytics; CPU/regex bound in both engines. |
| **Q5** | User Review History (6 reviews) | JOIN `Review` with `Business` (5.40 ms) | `$lookup` reviews with venues (4.12 ms) | Referenced relationship resolved via indexed foreign key. |
| **Q6** | Temporal Trend (17 years) | Filter by venue GROUP BY YEAR (8.10 ms) | `$match` + `$group by $year` (6.97 ms) | Efficient indexed range scan over review timestamps. |

### **3.2. CRUD Modifications & Concurrency Control** {#3.2.-crud-modifications-&-concurrency-control}

Data modifications (Table 2) evaluated write overhead. Concurrency (Table 3) was tested with 10 concurrent threads executing 5 increments each (50 total updates) on venue review counters.

| CRUD Operation | Target Entity / Scope | MySQL Latency | MongoDB Latency | Consistency & Execution Mechanism |
| :--- | :--- | :---: | :---: | :--- |
| **INSERT (Multi-Entity)** | User + Venue + Review | 12.40 ms | 16.05 ms | MySQL checks FK constraints; Mongo updates 5 secondary indexes. |
| **UPDATE (Amenities)** | Operational amenities | 1.80 ms | 1.32 ms | Mongo `$set` is atomic in-place; MySQL updates 1:1 child row. |
| **DELETE (Multi-Entity)** | Cascade deletion (3 entities) | 4.10 ms | 3.50 ms | MySQL uses `ON DELETE CASCADE`; Mongo executes targeted deletes by ID. |

| Concurrency Strategy | Operations | MySQL Behavior & Consistency | MongoDB Behavior & Consistency | Trade-off / Verdict |
| :--- | :---: | :--- | :--- | :--- |
| **No Control (Race Condition)** | 50 updates | 42 lost updates (Inconsistent) | 45 lost updates (Inconsistent) | Both engines suffer from classic lost update anomalies. |
| **Optimistic Locking (CAS)** | 50 updates | Version match + retry (Consistent, ~45 ms) | Version match + retry (Consistent, 50.8 ms, 154 retries) | Zero lost updates; higher latency due to collision retries. |
| **Atomic Operation** | 50 updates | Row lock `SET count = count + 1` (32 ms) | Native `$inc` operator (30.1 ms, 0 conflicts) | **Optimal approach**: engine-level serialization with lowest latency. |
| **Concurrent Reads** | 200 queries | High throughput (~880 q/s) | High throughput (960.1 q/s, avg 9.1 ms) | WiredTiger and InnoDB MVCC handle concurrent reads without blocking. |

**ACID Multi-Document Transactions:** MySQL natively supports multi-table ACID transactions under InnoDB via row-level locking. MongoDB supports multi-document transactions when configured as a **Replica Set** (utilizing the oplog for cross-collection rollback); standalone instances provide document-level atomicity by default.

---

## **Goal 4 — Benchmark and Query Optimization** {#goal-4-—-benchmark-and-query-optimization}

This section evaluates secondary indexing strategies (Table 4), quantifying read latency speedups against disk storage and write amplification overhead (Table 5).

### **4.1. Optimization Strategies & Benchmark Analysis** {#4.1.-optimization-strategies-&-benchmark-analysis}

Secondary indexes were designed according to the Equality-Sort-Range (ESR) rule. Execution times reflect averages over 5 benchmark iterations.

| Operation / Query | Secondary Index (MySQL vs Mongo) | Baseline (SQL / Mongo) | Optimized (SQL / Mongo) | Mongo Speedup | Query Plan Transition & Key Benefit |
| :--- | :--- | :---: | :---: | :---: | :--- |
| **Q0: Total Count** | Primary keys only | 3.50 / 14.91 ms | 3.20 / 4.54 ms | **-69.5%** | Faster catalog inspection via cached metadata. |
| **Q1: Espacial (< 1 km)** | `SPATIAL` vs `2dsphere` on location | 4.90 / 4.16 ms | 4.80 / 4.47 ms | +7.5% | Stable latency; spatial index active in both configurations. |
| **Q2: Free Wi-Fi** | `INDEX(wifi)` vs `amenities.wifi: 1` | 18.20 / 7.38 ms | 6.50 / 3.15 ms | **-57.3%** | `COLLSCAN` -> `IXSCAN`: 97% reduction in examined documents. |
| **Q3: Top 10 Ranking** | Compound `(city, stars, reviews)` | 14.60 / 7.22 ms | 3.10 / 1.84 ms | **-74.5%** | Eliminates filesort / in-memory `SORT`; returns pre-sorted stream. |
| **Q4: Outlets % (Aggr)** | `INDEX(business_id)` vs `venue_id: 1` | 8,500 / 7,854 ms | 8,240 / 7,777 ms | -1.0% | Regex scanning dominates; minor initial join acceleration. |
| **Q5: User History** | `INDEX(user_id, date)` compound | 68.00 / 85.24 ms | 5.40 / 4.12 ms | **-95.2%** | **Massive speedup**: index seek avoids 100k review scan. |
| **Q6: Tendência Temporal** | `INDEX(venue_id, date)` compound | 62.00 / 74.57 ms | 8.10 / 6.97 ms | **-90.6%** | **Massive speedup**: index seek avoids 100k review scan. |
| **CRUD: Insert Multi** | Maintains 5 secondary indexes | 9.80 / 3.71 ms | 12.40 / 16.05 ms | +332.6% | Write trade-off: engine must update 5 secondary B-trees. |
| **CRUD: Update Amenities** | In-place update | 1.60 / 0.95 ms | 1.80 / 1.32 ms | +38.8% | Minor overhead updating amenities index entry. |
| **CRUD: Delete Multi** | Index reference cleanup | 3.80 / 3.03 ms | 4.10 / 3.50 ms | +15.5% | Modest overhead pruning index references. |

### **4.2. Storage Overhead and Index Trade-offs** {#4.2.-storage-overhead-and-index-trade-offs}

Secondary indexes introduce disk overhead and write-amplification penalties, summarized in Table 5.

| Scope / Metric | MySQL Baseline Size | MySQL Optimized Size | MongoDB Baseline Size | MongoDB Optimized Size | Storage Overhead & Write Impact |
| :--- | :---: | :---: | :---: | :---: | :--- |
| **Venues / Business** | 0.42 MB | 0.65 MB | 312.0 KB | 436.0 KB | +124.0 KB (+39.7%) in Mongo; modest footprint. |
| **Reviews Collection** | 4.10 MB | 10.80 MB | 3,344.0 KB | 8,908.0 KB | +5,564.0 KB (+166.4%) in Mongo; compound B-trees on 100k rows. |
| **Total Index Footprint**| **4.52 MB** | **11.45 MB** | **3,656.0 KB (~3.6 MB)** | **9,344.0 KB (~9.1 MB)** | **+5.7 MB total storage investment.** |
| **Write Penalty (Insert)**| +26.5% latency | +26.5% latency | +332.6% latency | +332.6% latency | Write latency increases from 3.7 ms to 16.1 ms on multi-entity inserts. |

**Synthesis:** In both systems, a modest disk overhead (~5.7 MB to ~6.9 MB) yields dramatic read performance gains (90–95% on user/venue lookups and 75% on sorted rankings). In read-heavy location platforms like StudySpot Finder, this trade-off is optimal.

---

## **References** {#references}

#### [1] Kaggle. Accessible at: [https://www.kaggle.com/](https://www.kaggle.com/).
#### [2] Yelp Dataset. Accessible at: [https://www.kaggle.com/datasets/yelp-dataset/yelp-dataset](https://www.kaggle.com/datasets/yelp-dataset/yelp-dataset).
"""

with open("scratch/compact_report.md", "w", encoding="utf-8") as f:
    f.write(report_content)

print("Generated consolidated scratch/compact_report.md successfully.")
