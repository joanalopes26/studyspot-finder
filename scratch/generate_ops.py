import json

ops = [
    # -------------------------------------------------------------------------
    # 3.2. QUERIES IN MONGODB
    # -------------------------------------------------------------------------
    {
        "op": "append",
        "text": "To evaluate MongoDB's document model under realistic operational conditions, we implemented seven representative queries (Q0–Q6) matching the project requirements, alongside multi-entity CRUD operations and concurrency control mechanisms. Thanks to embedded subdocuments (amenities, location, recent_reviews), several queries avoid expensive multi-collection joins altogether."
    },
    {
        "op": "append",
        "text": "Table 2 summarizes the query design, project requirement mapping, and the specific MongoDB operators utilized."
    },
    {
        "op": "insert-table",
        "table_data": [
            ["Query", "Project Requirement", "Target Collection(s)", "MongoDB Operators & Pipeline Stages", "Relational Join Avoidance"],
            ["Q0", "Simple Count (Baseline)", "venues", "count_documents({})", "Single collection read (0 joins)"],
            ["Q1", "Spatial Proximity (< 1 km)", "venues", "$near, $geometry (Point), $maxDistance: 1000", "2dsphere spatial index on embedded location"],
            ["Q2", "Filter + Projection", "venues", "find({\"amenities.wifi\": \"free\"}), projection", "Avoids join: amenities embedded in venue document"],
            ["Q3", "Filtering + Sorting (Top-N)", "venues", "find({\"city\": \"Santa Barbara\"}), sort(stars: -1, review_count: -1), limit(10)", "Pre-aggregated stars in venue (0 joins)"],
            ["Q4", "Aggregation Multi-entity", "reviews → venues", "aggregate: $lookup, $regexMatch (\"outlet\"), $group by city, $cond percentage", "Cross-collection join via $lookup pipeline"],
            ["Q5", "Multi-entity History", "reviews → venues", "find active user, find(user_id), $lookup on venues", "References resolved via single $lookup"],
            ["Q6", "Temporal Trend", "reviews", "find popular venue, $match(venue_id), $group by $year(date), $avg(stars)", "Single collection aggregation on reviews"]
        ],
        "table_header_bold": True,
        "table_header_bg_color": "#e8f0fe",
        "table_border_color": "#dadce0",
        "table_border_width": 1,
        "table_font_size": 9
    },
    {
        "op": "append",
        "text": "Table 3 presents the execution latency, result volume, and behavioral characteristics measured on the populated database (100,000 reviews, 4,832 venues, 79,874 users)."
    },
    {
        "op": "insert-table",
        "table_data": [
            ["Query", "Description", "Result Count", "Execution Time (ms)", "Execution Notes"],
            ["Q0", "Total count of study spots", "4,832 venues", "4.54 ms", "Fast collection scan across primary metadata"],
            ["Q1", "Venues within 1 km of Downtown Santa Barbara", "45 venues", "4.47 ms", "Calculated via 2dsphere index around [-119.70, 34.42]"],
            ["Q2", "Cafes/Bakeries with free Wi-Fi", "94 venues", "3.15 ms", "Direct index scan on embedded amenities.wifi"],
            ["Q3", "Top 10 rated study spots in Santa Barbara", "10 venues", "1.84 ms", "Indexed equality on city and index-ordered sort"],
            ["Q4", "% reviews mentioning outlets per city", "386 cities", "7,776.56 ms", "Full dataset scan: 100k reviews regex scanned and joined"],
            ["Q5", "Review history of top user (Hi10sGSZNxQH3NLyWSZ1oA)", "6 reviews / venues", "4.12 ms", "Indexed user_id lookup joined with venues"],
            ["Q6", "Historical yearly rating trend (Reading Terminal Market)", "17 years (2006–2022)", "6.97 ms", "Indexed venue_id filtered and grouped by $year"]
        ],
        "table_header_bold": True,
        "table_header_bg_color": "#e8f0fe",
        "table_border_color": "#dadce0",
        "table_border_width": 1,
        "table_font_size": 9
    },
    {
        "op": "append",
        "text": "Data modification (CRUD) operations were evaluated to assess write latency and document model characteristics. In MongoDB, multi-entity writes span independent collections while single-document updates exploit document-level atomicity."
    },
    {
        "op": "insert-table",
        "table_data": [
            ["CRUD Operation", "Target Entity / Collections", "Execution Time (ms)", "Mechanism & Consistency Guarantee"],
            ["INSERT (Multi-Entity)", "users, venues, reviews", "16.05 ms", "Sequential insertion across 3 collections; maintains secondary indexes"],
            ["UPDATE (Amenities)", "venues", "1.32 ms", "In-place atomic $set on embedded amenities.wifi and noise_level"],
            ["DELETE (Multi-Entity)", "reviews, venues, users", "3.50 ms", "Targeted delete_one by primary _id key across all 3 collections"]
        ],
        "table_header_bold": True,
        "table_header_bg_color": "#e8f0fe",
        "table_border_color": "#dadce0",
        "table_border_width": 1,
        "table_font_size": 9
    },
    {
        "op": "append",
        "text": "Concurrency and transaction safety were tested using 10 concurrent client worker threads executing 5 updates each (50 total increments) against venue review counts, alongside concurrent analytical reads (Table 5)."
    },
    {
        "op": "insert-table",
        "table_data": [
            ["Concurrency Strategy", "Operations", "Expected vs Actual", "Conflicts", "Avg Latency (ms)", "Consistency Outcome"],
            ["No Control (Read-Modify-Write)", "50 updates", "Expected 135 -> Got 90", "0", "30.6 ms", "INCONSISTENT (45 lost updates due to race conditions)"],
            ["Optimistic Locking (CAS + Retry)", "50 updates", "Expected 135 -> Got 135", "154 retries", "50.8 ms", "CONSISTENT (version match ensures zero lost updates)"],
            ["Atomic Operator ($inc)", "50 updates", "Expected 135 -> Got 135", "0", "30.1 ms", "CONSISTENT (native engine-level serialization in WiredTiger)"],
            ["Concurrent Reads (Throughput)", "200 queries", "200 successful", "0", "9.1 ms", "Throughput: 960.1 queries/sec under 10 active clients"]
        ],
        "table_header_bold": True,
        "table_header_bg_color": "#e8f0fe",
        "table_border_color": "#dadce0",
        "table_border_width": 1,
        "table_font_size": 9
    },
    {
        "op": "append",
        "text": "Regarding ACID transactions: In MongoDB standalone instances, multi-document transactions across collections require a Replica Set deployment (for oplog tracking). Single-document operations remain strictly atomic and isolated by default under WiredTiger."
    },

    # -------------------------------------------------------------------------
    # GOAL 4 - BENCHMARK & QUERY OPTIMIZATION
    # -------------------------------------------------------------------------
    {
        "op": "heading",
        "text": "Goal 4 — Benchmark and Query Optimization (MongoDB)",
        "level": "1"
    },
    {
        "op": "append",
        "text": "Goal 4 evaluates performance bottlenecks and applies principled indexing strategies to optimize read latencies in MongoDB while measuring the trade-offs on disk storage and write amplification."
    },
    {
        "op": "heading",
        "text": "4.1. Proposed Indexes & Optimization Strategy",
        "level": "2"
    },
    {
        "op": "append",
        "text": "Based on access patterns identified in Goal 3, we designed six secondary indexes adhering to the Equality-Sort-Range (ESR) rule and spatial indexing standards (Table 6)."
    },
    {
        "op": "insert-table",
        "table_data": [
            ["Collection", "Index Keys & Specification", "Index Type", "Target Query", "Design Justification & Optimization Rationale"],
            ["venues", "location: \"2dsphere\"", "Geospatial", "Q1", "Mandatory for $near and geoWithin queries; avoids full collection scan."],
            ["venues", "amenities.wifi: 1", "Single Field", "Q2", "Indexes embedded subdocument attribute; converts COLLSCAN to IXSCAN."],
            ["venues", "city: 1, stars: -1, review_count: -1", "Compound (ESR)", "Q3", "Follows ESR: filters on city, returns pre-sorted stream, avoids in-memory sort."],
            ["reviews", "venue_id: 1", "Single Field / FK", "Q4, Q6", "Accelerates $lookup join stages from venues and venue review matching."],
            ["reviews", "user_id: 1, date: -1", "Compound", "Q5", "Enables rapid user history retrieval and chronologically ordered review lists."],
            ["reviews", "venue_id: 1, date: 1", "Compound", "Q6", "Allows targeted range scans by venue_id and date for temporal aggregations."]
        ],
        "table_header_bold": True,
        "table_header_bg_color": "#e8f0fe",
        "table_border_color": "#dadce0",
        "table_border_width": 1,
        "table_font_size": 9
    },
    {
        "op": "heading",
        "text": "4.2. Performance Benchmark: Baseline vs. Optimized",
        "level": "2"
    },
    {
        "op": "append",
        "text": "We executed a benchmark comparing the baseline (secondary indexes dropped, leaving only primary _id and spatial location) against the post-optimization state across 5 iterations each. Table 7 presents the comparative execution times."
    },
    {
        "op": "insert-table",
        "table_data": [
            ["Operation / Query", "Baseline Latency (ms)", "Optimized Latency (ms)", "Variation (%)", "Performance Impact Summary"],
            ["Q0: Contagem Total", "14.91 ms", "4.54 ms", "-69.5%", "Faster catalog inspection via metadata caching"],
            ["Q1: Espacial (< 1 km)", "4.16 ms", "4.47 ms", "+7.5%", "Stable latency (2dsphere active in both configurations)"],
            ["Q2: Free Wi-Fi", "7.38 ms", "3.15 ms", "-57.3%", "Significant speedup via amenities.wifi index scan"],
            ["Q3: Top 10 Ranking", "7.22 ms", "1.84 ms", "-74.5%", "Major improvement: eliminates in-memory sort stage"],
            ["Q4: Outlets % (Aggr)", "7,853.85 ms", "7,776.56 ms", "-1.0%", "CPU/regex bound; slight speedup on initial $lookup join"],
            ["Q5: User History", "85.24 ms", "4.12 ms", "-95.2%", "Dramatically faster: avoids 100k review scan for user_id"],
            ["Q6: Tendência Temporal", "74.57 ms", "6.97 ms", "-90.6%", "Massive gain: avoids scanning 100k reviews for venue_id"],
            ["CRUD: Insert Multi", "3.71 ms", "16.05 ms", "+332.6%", "Write overhead: engine must update 5 secondary B-trees"],
            ["CRUD: Update Amenities", "0.95 ms", "1.32 ms", "+38.8%", "Minor overhead updating amenities.wifi index entry"],
            ["CRUD: Delete Multi", "3.03 ms", "3.50 ms", "+15.5%", "Modest overhead removing index pointers"]
        ],
        "table_header_bold": True,
        "table_header_bg_color": "#e8f0fe",
        "table_border_color": "#dadce0",
        "table_border_width": 1,
        "table_font_size": 9
    },
    {
        "op": "heading",
        "text": "4.3. Query Plan Analysis (.explain(\"executionStats\"))",
        "level": "2"
    },
    {
        "op": "append",
        "text": "Using MongoDB's explain(\"executionStats\"), we verified internal query execution plans before and after indexing for Q2 and Q3 (Table 8)."
    },
    {
        "op": "insert-table",
        "table_data": [
            ["Query", "Execution Metric", "Baseline (No Secondary Indexes)", "Optimized (With Indexes)", "Execution Plan Assessment"],
            ["Q2 (Free Wi-Fi)", "Execution Stage", "COLLSCAN (PROJECTION_DEFAULT)", "IXSCAN (amenities.wifi_1)", "Transitions from full table scan to selective B-tree probe"],
            ["Q2 (Free Wi-Fi)", "Documents Examined", "4,832 documents", "144 keys examined", "97.0% reduction in inspected records (returns 94 results)"],
            ["Q3 (Top 10)", "Execution Stage", "COLLSCAN + in-memory SORT", "IXSCAN (city_1_stars_-1_review_count_-1)", "B-tree index returns presorted keys directly"],
            ["Q3 (Top 10)", "In-Memory Sort", "True (uses SORT buffer)", "False (LIMIT stage directly on index)", "Zero memory overhead; eliminates blocking sort risk"],
            ["Q3 (Top 10)", "Documents Examined", "4,832 documents", "10 keys examined", "Reads exactly 10 index keys to fulfill the limit requirement"]
        ],
        "table_header_bold": True,
        "table_header_bg_color": "#e8f0fe",
        "table_border_color": "#dadce0",
        "table_border_width": 1,
        "table_font_size": 9
    },
    {
        "op": "heading",
        "text": "4.4. Storage Overhead and Index Trade-offs",
        "level": "2"
    },
    {
        "op": "append",
        "text": "Creating secondary indexes introduces a trade-off between query acceleration and disk storage/write throughput. Table 9 quantifies the index storage footprint."
    },
    {
        "op": "insert-table",
        "table_data": [
            ["Collection", "Baseline Index Size (KB)", "Optimized Index Size (KB)", "Storage Overhead (Delta)", "Impact & Trade-off Assessment"],
            ["venues (4,832 docs)", "312.0 KB", "436.0 KB", "+124.0 KB (+39.7%)", "Minimal footprint; accommodates compound rating index."],
            ["reviews (100,000 docs)", "3,344.0 KB", "8,908.0 KB", "+5,564.0 KB (+166.4%)", "Expected growth: compound indexes on 100k review keys."],
            ["Total Storage", "3,656.0 KB (~3.6 MB)", "9,344.0 KB (~9.1 MB)", "+5,688.0 KB (+155.6%)", "High value trade-off: 5.7 MB disk cost yields 90–95% latency reduction."]
        ],
        "table_header_bold": True,
        "table_header_bg_color": "#e8f0fe",
        "table_border_color": "#dadce0",
        "table_border_width": 1,
        "table_font_size": 9
    },
    {
        "op": "append",
        "text": "Conclusion on MongoDB Optimization: The empirical results demonstrate that document-oriented indexing delivers exceptional speedups (up to 95.2% on multi-entity lookups and 74.5% on sorted rankings). While write latency increases proportionally on multi-entity inserts (from 3.71 ms to 16.05 ms) due to maintaining five B-tree indexes, this trade-off is well-aligned with read-heavy recommendation platforms such as StudySpot Finder."
    }
]

with open("scratch/goal3_4_ops.json", "w", encoding="utf-8") as f:
    json.dump(ops, f, indent=2, ensure_ascii=False)

print("Generated scratch/goal3_4_ops.json successfully.")
