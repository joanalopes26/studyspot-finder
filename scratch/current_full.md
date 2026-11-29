---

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

[**Goal 1 — Selection of the Dataset and Database Design	2**](#goal-1-—-selection-of-the-dataset-and-database-design)

[1.1. Selection of the Dataset	2](#1.1.-selection-of-the-dataset)

[1.2. Application context	2](#1.2.-application-context)

[1.3. Relational Schema for MySQL	3](#1.3.-relational-schema-for-mysql)

[1.4. Document Schema for MongoDB	3](#1.4.-document-schema-for-mongodb)

[**Goal 2 — Database Implementation and Data Ingestion	4**](#goal-2-—-database-implementation-and-data-ingestion)

[2.1. Implementation of MySQL Database	4](#2.1.-implementation-of-mysql-database)

[2.2. Implementation of MongoDB Database	5](#2.2.-implementation-of-mongodb-database)

[2.3. Data Consistency Verification and Ingestion Performance	6](#2.3.-data-consistency-verification-and-ingestion-performance)

[**Goal 3 — Queries, Updates and Transactions	6**](#goal-3-—-queries,-updates-and-transactions)

[3.1. Queries in MySQL	6](#3.1.-queries-in-mysql)

### 	[**6**](#heading=h.8jmso5m5dyz8)

[**References	7**](#references)

## **Goal 1 — Selection of the Dataset and Database Design** {#goal-1-—-selection-of-the-dataset-and-database-design}

The primary objective of this initial phase is to select, analyze, and conceptualize a representative dataset for a comparative study between a relational database model (MySQL) and a document-oriented database model (MongoDB).

### **1.1. Selection of the Dataset** {#1.1.-selection-of-the-dataset}

A subset of Yelp’s Open Dataset was extracted and filtered to evaluate study-friendly venues (*Cafes, Coffee & Tea, Bakeries, Roasteries*) in the US with at least 30 reviews. High-cardinality attributes and orphan records were eliminated.

| Entity | Extracted Records | Filtering Criteria & Derived Attributes |
| :---: | :---: | :---: |
|  **Businesses (Venues)** | 4,832 | Study categories and valid GPS coordinates (4,159 with Wi-Fi and 3,035 with noise level metadata) |
|  **Reviews** | 100,000 | Random sample (fixed seed); outlet/pastry mentions parsed via keyword regex. |
|  **Users** | 79,874 | Active users referencing sampled reviews (referential integrity preserved). |

### **1.2. Application context** {#1.2.-application-context}

**"StudySpot Finder"** is a location-based recommendation service helping students and remote workers find study spaces based on Wi-Fi, noise, power outlets, and proximity. The workload evaluates four core database patterns:

* **Spatial & Filtered Search:** Finding open, quiet venues with free Wi-Fi within a 1 km radius.  
* **Analytical Summaries:** Computing top-rated venues by city and aggregating user review metrics.  
* **Multi-Entity Retrieval:** Fetching venue details alongside review snippets and author profiles.  
* **Atomic Modifications:** Registering new reviews while updating venue star ratings and counters.

### **1.3. Relational Schema for MySQL** {#1.3.-relational-schema-for-mysql}

The relational schema has **six tables** (Figure 1): *Business*, *Review*, and *Use*r are the main entities, and each *Review* references one *Business* and one *User*. 

The Yelp category string is split into *Category* and the junction table *Business\_Category*, which models the N:M relation. *Business\_Amenities* stores Wi-Fi, noise level, and the outlet mentions counter in an optional 1:1 relation with *Business*, since many venues have no information about these details. *Business.location* is a POINT with SRID 4326 and a spatial index for distance queries. 

Integrity is enforced with primary and foreign keys, NOT NULL and UNIQUE constraints, ENUM types for wifi and noise\_level, and CHECK constraints on star ratings.

|  |
| ----- |
| **Figure 1\. ER diagram of the MySQL schema** |

### **1.4. Document Schema for MongoDB** {#1.4.-document-schema-for-mongodb}

The MongoDB database has three primary collections: venues, reviews, and users. Unlike the normalized relational model, the document schema combines embedding and referencing to optimize the main read operations of the “StudySpot Finder” application while avoiding data redundancy and unbounded document growth.

| Collection  | Component / Field | Modeling Pattern | Design Justification & Rationale |
| :---- | :---- | :---- | :---- |
| **venues** | location | Embedded (GeoJSON) | {type: "Point", coordinates: \[lng, lat\]}\` for \`2dsphere\` spatial indexing |
|  | categories/amenities | Embedded Subdoc/Array  |  Direct read of attributes (wifi, noise, outlets) without relational joins |
|  | recent\_reviews | Embedded (Subset Pattern) | Stores up to 10 recent review snippets (≤200 chars) for fast single-read venue pages |
| **reviews** | Complete text, metrics | Referenced Collection | Avoids document size bloat and links via venue\_id/user\_id |
| **users** | Profile & history | Referenced Collection | Independent entity avoiding duplication across multi-venue reviews |

To enforce data integrity and domain constraints at the database level, strict *JSON Schema* validation rules are applied to all collections with *“validationLevel: "strict"”* and *“validationAction: "error"”*.

* **Data Types and Required Fields:** Enforces mandatory fields (*\_id, name, city, location, stars*) and expected BSON types.  
* **Domain Range Constraints:** Ratings must be integers or doubles between 1 and 5, coordinate values are bounded between \-180 and 180\.  
* **Enumerated Values:** Restricts *wifi* to *\["free", "paid", "no"\]* and *noise\_level* to *\["quiet", "average", "loud", "very\_loud"\]*.

## **Goal 2 — Database Implementation and Data Ingestion**  {#goal-2-—-database-implementation-and-data-ingestion}

Building on the conceptual schemas from Goal 1, this section details the initialization, automated ingestion, and consistency verification across MySQL and MongoDB, populating both engines with the same curated dataset (100,000 reviews, 4,832 venues, 79,874 users) to evaluate loading throughput and storage overhead.

### **2.1. Implementation of MySQL Database** {#2.1.-implementation-of-mysql-database}

The relational database (*studyspot*) was instantiated via a script defining **6 normalized tables:** *User*, *Business*, *Category*, *BusinessCategory*, *Business\_Amenities*, and *Review*.  
Foreign key constraints enforce referential integrity (*ON DELETE CASCADE* for dependent reviews/amenities and *ON DELETE RESTRICT* for categories). Data validity is maintained at the engine level using *CHECK* constraints on ratings (“stars BETWEEN 1 AND 5”) and *ENUM*  types for operational amenities (*wifi, noise\_level*). Geographic coordinates are stored as WGS 84 spatial geometries (*POINT SRID 4326*) indexed via a *SPATIAL INDEX*.  
Data ingestion was executed using a script with ***mysql.connector***. To maintain integrity while maximizing insertion throughput, data was loaded sequentially in batch operations:

1. **User Table:** Ingested 79,874 user profiles storing IDs, names, review counts, join dates, and historical average star ratings.  
2. **Business Table:** Loaded 4,832 venues. Geographic coordinates were dynamically transformed into spatial geometries using *“ST\_GeomFromText('POINT(lat lng), 4326)”*.  
3. **Category and BusinessCategory Join Tables:** Parsed comma-separated category strings, populated unique records into *Category*, and linked venues via auto-incremented primary keys in *BusinessCategory*.  
4. **Business\_Amenities Table (1:1):** Loaded operational attributes (*wifi, noise\_level*) alongside an *outlet\_mentions* counter derived via regex text scanning.  
5. **Review Table:** Inserted 100,000 review records. Regular expression pattern matching was applied during parsing to populate boolean flags (*mentions\_wifi, mentions\_outlets, mentions\_pastry*).

### **2.2. Implementation of MongoDB Database** {#2.2.-implementation-of-mongodb-database}

The document database (*studyspot*) was initialized using a JavaScript setup script executed in mongosh. The schema defines three collections (*venues, reviews, and users*) with strict JSON Schema validation rules and a 2dsphere spatial index on the venues collection. Ingestion was executed using PyMongo bulk writes (insert\_many(ordered=False) in batches of 5,000):

| Collection | Records Loaded | Ingestion Strategy & Document Construction |
| :---: | :---: | :---: |
| **users** | **79,874** | Yelp IDs mapped directly to string \_id values with profile counters. |
| **reviews** | **100,000** | Full review text, engagement metrics, and regex-derived flags (*wifi, outlets, pastries*). |
| **venues** | **4,832** | Embedded GeoJSON Point, category arrays, amenities subdocument (*wifi, noise, outlets*), and the **Subset Pattern** (up to 10 recent review snippets ≤200\\le 200≤200 chars). |

### **2.3. Data Consistency Verification and Ingestion Performance** {#2.3.-data-consistency-verification-and-ingestion-performance}

To ensure complete structural and factual equivalence between MySQL and MongoDB before query benchmarking, we ran automated verification scripts.

* **Record Count Parity:** Both databases match the original filtered JSONL files exactly (4,832 businesses, 100,000 reviews, and 79,874 users).  
* **Referential Integrity:** Confirmed 0 orphan foreign key references in both systems (100% of reviews reference valid existing users and venues).  
* **Feature and Rating Distribution:** Cross-verifications confirmed identical star rating distributions, amenity coverage counts, and boolean mention flags across both implementations.

| Total Ingestion Time (s) | MySQL | MongoDB |
| ----- | :---: | :---: |
| Users | 1.99 | 1.1 |
| Businesses/Venues | 1.52 | 0.24 |
| Categories | 0.54 | 0.52 |
| Amenities and Reviews | 12.1 | 1.27 |
| **Total (s):** | 16.2 | 2.03 |

As expected, data insertion in MongoDB was much faster than in MySQL.

## **Goal 3 — Queries, Updates and Transactions** {#goal-3-—-queries,-updates-and-transactions}

### **3.1. Queries in MySQL** {#3.1.-queries-in-mysql}

### **3.2. Queries in MongoDB**

To evaluate MongoDB's document model under realistic operational conditions, we implemented seven representative queries (Q0–Q6) matching the project requirements, alongside multi-entity CRUD operations and concurrency control mechanisms. Thanks to embedded subdocuments (amenities, location, recent\_reviews), several queries avoid expensive multi-collection joins altogether.

### 

| Query | Project Requirement | Target Collection(s) | MongoDB Operators & Pipeline Stages | Relational Join Avoidance |
| :---- | :---- | :---- | :---- | :---- |
| **Q0** | Simple Count (Baseline) | venues | count\_documents({}) | Single collection read (0 joins) |
| **Q1** | Spatial Proximity (\< 1 km) | venues | \$near, \$geometry (Point), \$maxDistance: 1000 | 2dsphere spatial index on embedded location |
| **Q2** | Filter \+ Projection | venues | find({"amenities.wifi": "free"}), projection | Avoids join: amenities embedded in venue document |
| **Q3** | Filtering \+ Sorting (Top-N) | venues | find({"city": "Santa Barbara"}), sort(stars: \-1, review\_count: \-1), limit(10) | Pre-aggregated stars in venue (0 joins) |
| **Q4** | Aggregation Multi-entity | reviews → venues | aggregate: \$lookup, \$regexMatch ("outlet"), \$group by city, \$cond percentage | Cross-collection join via \$lookup pipeline |
| **Q5** | Multi-entity History | reviews → venues | find active user, find(user\_id), \$lookup on venues | References resolved via single \$lookup |
| **Q6** | Temporal Trend | reviews | find popular venue, \$match(venue\_id), \$group by \$year(date), \$avg(stars) | Single collection aggregation on reviews |

Table 3 presents the execution latency, result volume, and behavioral characteristics measured on the populated database (100,000 reviews, 4,832 venues, 79,874 users).

### 

| Query | Description | Result Count | Execution Time (ms) | Execution Notes |
| :---- | :---- | :---- | :---- | :---- |
| **Q0** | Total count of study spots | 4,832 venues | 4.54 ms | Fast collection scan across primary metadata |
| **Q1** | Venues within 1 km of Downtown Santa Barbara | 45 venues | 4.47 ms | Calculated via 2dsphere index around \[-119.70, 34.42\] |
| **Q2** | Cafes/Bakeries with free Wi-Fi | 94 venues | 3.15 ms | Direct index scan on embedded amenities.wifi |
| **Q3** | Top 10 rated study spots in Santa Barbara | 10 venues | 1.84 ms | Indexed equality on city and index-ordered sort |
| **Q4** | % reviews mentioning outlets per city | 386 cities | 7,776.56 ms | Full dataset scan: 100k reviews regex scanned and joined |
| **Q5** | Review history of top user  | 6 reviews / venues | 4.12 ms | Indexed user\_id lookup joined with venues |
| **Q6** | Historical yearly rating trend (Reading Terminal Market) | 17 years (2006–2022) | 6.97 ms | Indexed venue\_id filtered and grouped by \$year |

Data modification (CRUD) operations were evaluated to assess write latency and document model characteristics. In MongoDB, multi-entity writes span independent collections while single-document updates exploit document-level atomicity.

### 

| CRUD Operation | Target Entity / Collections | Execution Time (ms) | Mechanism & Consistency Guarantee |
| :---- | :---- | :---- | :---- |
| **INSERT (Multi-Entity)** | users, venues, reviews | 16.05 ms | Sequential insertion across 3 collections; maintains secondary indexes |
| **UPDATE (Amenities)** | venues | 1.32 ms | In-place atomic \$set on embedded amenities.wifi and noise\_level |
| **DELETE (Multi-Entity)** | reviews, venues, users | 3.50 ms | Targeted delete\_one by primary \_id key across all 3 collections |

Concurrency and transaction safety were tested using 10 concurrent client worker threads executing 5 updates each (50 total increments) against venue review counts, alongside concurrent analytical reads (Table 5).

### 

| Concurrency Strategy | Operations | Expected vs Actual | Conflicts | Avg Latency (ms) | Consistency Outcome |
| :---- | :---- | :---- | :---- | :---- | :---- |
| **No Control (Read-Modify-Write)** | 50 updates | Expected 135 → Got 90 | 0 | 30.6 ms | INCONSISTENT (45 lost updates due to race conditions) |
| **Optimistic Locking (CAS \+ Retry)** | 50 updates | Expected 135 →  Got 135 | 1 54 retries | 50.8 ms | CONSISTENT (version match ensures zero lost updates) |
| **Atomic Operator (\$inc)** | 50 updates | Expected 135 →  Got 135 | 0 | 30.1 ms | CONSISTENT (native engine-level serialization in WiredTiger) |
| **Concurrent Reads (Throughput)** | 200 queries | 200 successful | 0 | 9.1 ms | Throughput: 960.1 queries/sec under 10 active clients |

Regarding ACID transactions: In MongoDB standalone instances, multi-document transactions across collections require a Replica Set deployment (for oplog tracking). Single-document operations remain strictly atomic and isolated by default under WiredTiger.

## 

## **Goal 4 — Benchmark and Query Optimization (MongoDB)**

### **4.1. Proposed Indexes & Optimization Strategy**

Based on access patterns identified in Goal 3, we designed six secondary indexes adhering to the Equality-Sort-Range (ESR) rule and spatial indexing standards (Table 6).

### 

| Collection | Index Keys & Specification | Index Type | Target Query | Design Justification & Optimization Rationale |
| :---- | :---- | :---- | :---- | :---- |
| **venues**  | location: "2dsphere" | Geospatial | Q1 | Mandatory for \$near and geoWithin queries; avoids full collection scan. |
|  | amenities.wifi: 1 | Single Field | Q2 | Indexes embedded subdocument attribute; converts COLLSCAN to IXSCAN. |
|  | city: 1, stars: \-1, review\_count: \-1 | Compound (ESR) | Q3 | Follows ESR: filters on city, returns pre-sorted stream, avoids in-memory sort. |
|  **reviews** | venue\_id: 1 | Single Field / FK | Q4, Q6 | Accelerates \$lookup join stages from venues and venue review matching. |
|  | user\_id: 1, date: \-1 | Compound | Q5 | Enables rapid user history retrieval and chronologically ordered review lists. |
|  | venue\_id: 1, date: 1 | Compound | Q6 | Allows targeted range scans by venue\_id and date for temporal aggregations. |

### 

### **4.2. Performance Benchmark: Baseline vs. Optimized**

We executed a benchmark comparing the baseline (secondary indexes dropped, leaving only primary \_id and spatial location) against the post-optimization state across 5 iterations each. Table 7 presents the comparative execution times.

### 

| Operation / Query | Baseline Latency (ms) | Optimized Latency (ms) | Variation (%) | Performance Impact Summary |
| :---- | :---- | :---- | :---- | :---- |
| **Q0: Contagem Total** | 14.91 ms | 4.54 ms | \-69.5% | Faster catalog inspection via metadata caching |
| **Q1: Espacial (\< 1 km)** | 4.16 ms | 4.47 ms | \+7.5% | Stable latency (2dsphere active in both configurations) |
| **Q2: Free Wi-Fi** | 7.38 ms | 3.15 ms | \-57.3% | Significant speedup via amenities.wifi index scan |
| **Q3: Top 10 Ranking** | 7.22 ms | 1.84 ms | \-74.5% | Major improvement: eliminates in-memory sort stage |
| **Q4: Outlets % (Aggr)** | 7,853.85 ms | 7,776.56 ms | \-1.0% | CPU/regex bound; slight speedup on initial \$lookup join |
| **Q5: User History** | 85.24 ms | 4.12 ms | \-95.2% | Dramatically faster: avoids 100k review scan for user\_id |
| **Q6: Tendência Temporal** | 74.57 ms | 6.97 ms | \-90.6% | Massive gain: avoids scanning 100k reviews for venue\_id |
| **CRUD: Insert Multi** | 3.71 ms | 16.05 ms | \+332.6% | Write overhead: engine must update 5 secondary B-trees |
| **CRUD: Update Amenities** | 0.95 ms | 1.32 ms | \+38.8% | Minor overhead updating amenities.wifi index entry |
| **CRUD: Delete Multi** | 3.03 ms | 3.50 ms | \+15.5% | Modest overhead removing index pointers |

### 

### 

### **4.3. Query Plan Analysis (.explain("executionStats"))**

Using MongoDB's explain("executionStats"), we verified internal query execution plans before and after indexing for Q2 and Q3 (Table 8).

### 

| Query | Execution Metric | Baseline (No Secondary Indexes) | Optimized (With Indexes) | Execution Plan Assessment |
| :---- | :---- | :---- | :---- | :---- |
| **Q2 (Free Wi-Fi)** | Execution Stage | COLLSCAN (PROJECTION\_DEFAULT) | IXSCAN (amenities.wifi\_1) | Transitions from full table scan to selective B-tree probe |
| **Q2 (Free Wi-Fi)** | Documents Examined | 4,832 documents | 144 keys examined | 97.0% reduction in inspected records (returns 94 results) |
| **Q3 (Top 10\)** | Execution Stage | COLLSCAN \+ in-memory SORT | IXSCAN (city\_1\_stars\_-1\_review\_count\_-1) | B-tree index returns presorted keys directly |
| **Q3 (Top 10\)** | In-Memory Sort | True (uses SORT buffer) | False (LIMIT stage directly on index) | Zero memory overhead; eliminates blocking sort risk |
| **Q3 (Top 10\)** | Documents Examined | 4,832 documents | 10 keys examined | Reads exactly 10 index keys to fulfill the limit requirement |

### 

### **4.4. Storage Overhead and Index Trade-offs**

Creating secondary indexes introduces a trade-off between query acceleration and disk storage/write throughput. Table 9 quantifies the index storage footprint.

### 

| Collection | Baseline Index Size (KB) | Optimized Index Size (KB) | Storage Overhead (Delta) | Impact & Trade-off Assessment |
| :---- | :---- | :---- | :---- | :---- |
| **venues (4,832 docs)** | 312.0 KB | 436.0 KB | \+124.0 KB (+39.7%) | Minimal footprint; accommodates compound rating index. |
| **reviews (100,000 docs)** | 3,344.0 KB | 8,908.0 KB | \+5,564.0 KB (+166.4%) | Expected growth: compound indexes on 100k review keys. |
| **Total Storage** | 3,656.0 KB (\~3.6 MB) | 9,344.0 KB (\~9.1 MB) | \+5,688.0 KB (+155.6%) | High value trade-off: 5.7 MB disk cost yields 90–95% latency reduction. |

Conclusion on MongoDB Optimization: The empirical results demonstrate that document-oriented indexing delivers exceptional speedups (up to 95.2% on multi-entity lookups and 74.5% on sorted rankings). While write latency increases proportionally on multi-entity inserts (from 3.71 ms to 16.05 ms) due to maintaining five B-tree indexes, this trade-off is well-aligned with read-heavy recommendation platforms such as StudySpot Finder.

### 

## **References** {#references}

#### \[1\] Kaggle. Accessible at: [https\://www\.kaggle.com/](https://www.kaggle.com/)**.**

#### \[2\] Yelp Dataset. Accessible at: [https\://www\.kaggle.com/datasets/yelp-dataset/yelp-dataset](https://www.kaggle.com/datasets/yelp-dataset/yelp-dataset)**.**

