"""Curated technical interview question bank across roles and difficulties."""

from __future__ import annotations

from .models import Question

ROLES: dict[str, dict[str, str]] = {
    "software_engineer": {
        "label": "Software Engineer (DSA)",
        "description": "Data structures, algorithms, complexity analysis, and problem-solving.",
    },
    "backend_engineer": {
        "label": "Backend Engineer",
        "description": "APIs, databases, concurrency, caching, reliability, and security.",
    },
    "system_design": {
        "label": "System Design",
        "description": "Scalable architecture, distributed systems, data flow, and trade-offs.",
    },
    "python_engineer": {
        "label": "Python Engineer",
        "description": "Python internals, memory, GIL, asyncio, typing, and clean architecture.",
    },
    "ml_engineer": {
        "label": "ML / AI Engineer",
        "description": "Model training, evaluation, RAG, embeddings, overfitting, and serving.",
    },
}

DIFFICULTY_ORDER = ["easy", "medium", "hard"]

LEVEL_TO_INITIAL_DIFFICULTY = {
    "junior": "easy",
    "mid": "medium",
    "senior": "hard",
}

QUESTIONS: list[Question] = [
    # --- SOFTWARE ENGINEER (DSA) ---
    Question(
        id="swe-easy-fib",
        role="software_engineer",
        topic="Loops & Fibonacci Series",
        difficulty="easy",
        prompt=(
            "Write a Python program (define `fibonacci(n)`) that returns the first `n` terms of the "
            "Fibonacci series starting from `0, 1` (and you can also print them). Explain the time "
            "and space complexity compared to naive recursion."
        ),
        key_concepts=["Iterative loop", "Base cases (0, 1)", "Time complexity O(n)", "Space complexity", "Recursion trade-off"],
        concept_keywords={
            "Iterative loop": ["loop", "for", "while", "iterate", "iterative", "append", "a, b"],
            "Base cases (0, 1)": ["base case", "n <= 0", "0", "1", "empty"],
            "Time complexity O(n)": ["o(n)", "linear", "time complexity"],
            "Space complexity": ["space", "o(1)", "o(n)", "memory"],
            "Recursion trade-off": ["recursion", "recursive", "2^n", "exponential", "memoiz", "dp"],
        },
        follow_ups=[
            "How would you handle printing a huge Fibonacci term without keeping the entire list in memory?",
        ],
        hints=[
            "Track the previous two numbers `a, b = 0, 1` and update them inside a loop.",
            "Handle `n <= 0` returning `[]` and `n == 1` returning `[0]`.",
        ],
        ideal_outline=(
            "Use an iterative loop with two variables `a, b = 0, 1` appending `a` each step and updating "
            "`a, b = b, a + b`. Handle `n <= 0` cleanly. Runs in O(n) time instead of naive recursion's O(2^n)."
        ),
        supports_code=True,
        expected_complexity="O(n) time, O(n) output / O(1) extra space",
    ),
    Question(
        id="swe-easy-1",
        role="software_engineer",
        topic="Hash Maps & Arrays",
        difficulty="easy",
        prompt=(
            "Write a Python function `two_sum(nums, target)` that returns two distinct indices "
            "whose values sum to `target`. Explain your approach and compare it with brute force."
        ),
        key_concepts=["Hash map lookup", "Time complexity", "Space trade-off", "Edge cases", "Single-pass logic"],
        concept_keywords={
            "Hash map lookup": ["hash", "dict", "dictionary", "map", "complement", "seen"],
            "Time complexity": ["o(n)", "o(n^2)", "linear", "quadratic", "time complexity"],
            "Space trade-off": ["space", "memory", "o(n)", "o(1)", "trade-off", "tradeoff"],
            "Edge cases": ["duplicate", "negative", "empty", "no solution", "same index", "edge"],
            "Single-pass logic": ["single pass", "one pass", "check before insert", "iterate"],
        },
        follow_ups=[
            "How would your approach change if the input array were already sorted and you had to use O(1) extra space?",
            "What if there could be multiple valid pairs or duplicate values—how would you handle that cleanly?",
        ],
        hints=[
            "Think about what number you need to pair with the current element `x`.",
            "A hash map lets you check if `target - x` was already seen in O(1) average time.",
        ],
        ideal_outline=(
            "Start with the O(n^2) brute force nested loop. Optimize to a single-pass hash map storing "
            "`value -> index`, checking `target - num` before inserting to avoid reusing the same index. "
            "Time: O(n), Space: O(n). Mention duplicates, negative numbers, and missing pairs."
        ),
        supports_code=True,
        expected_complexity="O(n) time, O(n) space",
    ),
    Question(
        id="swe-easy-2",
        role="software_engineer",
        topic="Stacks & Parsing",
        difficulty="easy",
        prompt=(
            "Write a Python function `is_valid_brackets(s)` that returns `True` if a string containing "
            "`()`, `{}`, and `[]` has balanced brackets, and `False` otherwise. Explain your data structure "
            "choice and complexity."
        ),
        key_concepts=["Stack LIFO", "Bracket mapping", "Empty stack check", "Time & space complexity", "Odd length / early exit"],
        concept_keywords={
            "Stack LIFO": ["stack", "lifo", "push", "pop", "last in"],
            "Bracket mapping": ["map", "dict", "matching", "pair", "closing", "opening"],
            "Empty stack check": ["empty", "underflow", "leftover", "remaining", "not stack"],
            "Time & space complexity": ["o(n)", "linear", "time", "space"],
            "Odd length / early exit": ["odd", "early", "mismatch", "return false", "edge"],
        },
        follow_ups=[
            "If the input could be a multi-gigabyte stream of characters, what limits your stack solution and how would you monitor memory?",
        ],
        hints=[
            "The most recently opened bracket must always be the first one closed.",
            "Don't forget to verify the stack is completely empty after scanning the whole string.",
        ],
        ideal_outline=(
            "Use a stack (LIFO) and a closing->opening bracket map. Push opening brackets; for closing brackets, "
            "ensure the stack is non-empty and the popped element matches. Return `len(stack) == 0`. "
            "Complexity: O(n) time and O(n) worst-case space."
        ),
        supports_code=True,
        expected_complexity="O(n) time, O(n) space",
    ),
    Question(
        id="swe-med-1",
        role="software_engineer",
        topic="LRU Cache Design",
        difficulty="medium",
        prompt=(
            "Design an LRU (Least Recently Used) cache supporting `get(key)` and `put(key, value)` "
            "in O(1) time. Explain the data structures you combine and how eviction works."
        ),
        key_concepts=["Hash map + Doubly linked list", "O(1) operations", "Move-to-front update", "Eviction policy", "OrderedDict / edge cases"],
        concept_keywords={
            "Hash map + Doubly linked list": ["doubly linked", "hash map", "dict", "linked list", "pointer", "node"],
            "O(1) operations": ["o(1)", "constant time"],
            "Move-to-front update": ["move", "head", "tail", "most recent", "update", "reorder"],
            "Eviction policy": ["evict", "capacity", "least recent", "remove"],
            "OrderedDict / edge cases": ["ordereddict", "capacity 0", "sentinel", "dummy", "overwrite", "thread"],
        },
        follow_ups=[
            "How would you make this LRU cache safe under high concurrency without turning every `get()` into a global bottleneck?",
            "When might LFU or a TTL-based cache outperform LRU?",
        ],
        hints=[
            "A hash map gives O(1) lookup, but you also need O(1) reordering and removal of arbitrary nodes.",
            "Dummy head and tail sentinel nodes simplify doubly linked list edge cases dramatically.",
        ],
        ideal_outline=(
            "Combine a hash map (`key -> node`) with a doubly linked list ordered by recency (dummy head/tail). "
            "`get` moves the node to MRU in O(1); `put` inserts/updates and evicts the LRU node when exceeding capacity. "
            "In Python, `collections.OrderedDict` offers `move_to_end` and `popitem(last=False)`."
        ),
        supports_code=False,
        expected_complexity="O(1) get/put, O(capacity) space",
    ),
    Question(
        id="swe-med-2",
        role="software_engineer",
        topic="Graphs & Shortest Path",
        difficulty="medium",
        prompt=(
            "Explain when you would choose BFS, Dijkstra's algorithm, or Bellman-Ford to find "
            "shortest paths in a graph. Include data structures, time complexities, and constraints."
        ),
        key_concepts=["BFS for unweighted", "Dijkstra with min-heap", "Bellman-Ford negative weights", "Negative cycles", "Complexity comparison"],
        concept_keywords={
            "BFS for unweighted": ["bfs", "breadth", "unweighted", "queue"],
            "Dijkstra with min-heap": ["dijkstra", "priority queue", "heap", "min-heap", "non-negative", "positive"],
            "Bellman-Ford negative weights": ["bellman", "negative weight", "relax"],
            "Negative cycles": ["negative cycle", "detect cycle", "infinite"],
            "Complexity comparison": ["v + e", "e log v", "v * e", "o(", "complexity"],
        },
        follow_ups=[
            "How would you modify Dijkstra's algorithm if you also needed to reconstruct the actual shortest path, not just its cost?",
        ],
        hints=[
            "Think about edge weights: all equal, non-negative, or potentially negative.",
            "Which algorithm breaks greedily when negative edges appear?",
        ],
        ideal_outline=(
            "BFS with a queue solves unweighted graphs in O(V+E). Dijkstra with a binary min-heap handles "
            "non-negative weights in O((V+E) log V). Bellman-Ford relaxes edges V-1 times to support negative "
            "weights in O(VE) and detects negative cycles on an extra pass."
        ),
        supports_code=False,
        expected_complexity="BFS O(V+E), Dijkstra O((V+E) log V), Bellman-Ford O(VE)",
    ),
    Question(
        id="swe-hard-1",
        role="software_engineer",
        topic="Dynamic Programming & Optimization",
        difficulty="hard",
        prompt=(
            "You need to implement a `merge_k_sorted_lists` function for K sorted linked lists "
            "containing N total elements. Compare approaches, analyze complexity, and discuss "
            "memory and cache trade-offs when N doesn't fit in memory."
        ),
        key_concepts=["Min-heap k-way merge", "Divide and conquer", "O(N log K) time", "External sort / disk", "Edge cases"],
        concept_keywords={
            "Min-heap k-way merge": ["heap", "priority queue", "min-heap", "heapq", "k-way"],
            "Divide and conquer": ["divide", "pairwise", "merge sort", "recursive"],
            "O(N log K) time": ["n log k", "log k", "o(k)", "complexity"],
            "External sort / disk": ["disk", "stream", "external", "buffer", "chunk", "memory", "generator"],
            "Edge cases": ["empty", "tie", "comparator", "duplicate", "single list"],
        },
        follow_ups=[
            "In Python, `heapq` fails if two list nodes have equal values and aren't comparable. How do you prevent that cleanly?",
        ],
        hints=[
            "Instead of comparing all K heads linearly, keep them in a structure that yields the min in O(log K).",
            "For disk-backed streams, think about external k-way merge with buffered readers.",
        ],
        ideal_outline=(
            "Min-heap of size K (pushing `(val, list_idx, node)`) gives O(N log K) time and O(K) extra space. "
            "Divide-and-conquer pairwise merging also gives O(N log K) time with O(1) auxiliary space iteratively. "
            "For larger-than-RAM data, use streaming buffered external k-way merge."
        ),
        supports_code=True,
        expected_complexity="O(N log K) time, O(K) heap space",
    ),
    Question(
        id="swe-hard-2",
        role="software_engineer",
        topic="Concurrency & Rate Limiting",
        difficulty="hard",
        prompt=(
            "Compare the Token Bucket, Leaky Bucket, and Sliding Window Log rate-limiting algorithms. "
            "How would you implement one accurately in a distributed multi-node environment?"
        ),
        key_concepts=["Token vs Leaky bucket", "Burst handling", "Sliding window trade-off", "Distributed state (Redis)", "Atomicity / Lua"],
        concept_keywords={
            "Token vs Leaky bucket": ["token bucket", "leaky bucket", "refill", "smooth"],
            "Burst handling": ["burst", "spike", "traffic"],
            "Sliding window trade-off": ["sliding window", "fixed window", "boundary", "memory"],
            "Distributed state (Redis)": ["redis", "distributed", "central", "shared", "clock skew"],
            "Atomicity / Lua": ["atomic", "lua", "race condition", "transaction", "lock"],
        },
        follow_ups=[
            "If Redis goes down temporarily, should your API rate limiter fail open or fail closed? Justify your choice.",
        ],
        hints=[
            "Contrast fixed-window boundary bursts with sliding windows and token buckets.",
            "Think about race conditions when two API nodes update the same counter simultaneously.",
        ],
        ideal_outline=(
            "Token bucket allows controlled bursts via refill rate. Leaky bucket enforces a smooth constant outflow. "
            "Sliding window log is exact but memory-heavy; sliding window counter approximates it cheaply. "
            "Across nodes, store state in Redis using atomic Lua scripts and plan for clock skew and fail-open/closed policy."
        ),
        supports_code=False,
        expected_complexity="O(1) time per request (token bucket / counter)",
    ),

    # --- BACKEND ENGINEER ---
    Question(
        id="be-easy-1",
        role="backend_engineer",
        topic="REST API Design & HTTP",
        difficulty="easy",
        prompt=(
            "Explain idempotency in HTTP APIs. Which HTTP methods are idempotent, why does it matter "
            "for payment or order endpoints, and how would you prevent duplicate charges on retries?"
        ),
        key_concepts=["HTTP method semantics", "Idempotency key", "Network retries", "Database uniqueness", "Status codes"],
        concept_keywords={
            "HTTP method semantics": ["get", "put", "delete", "post", "patch", "safe", "idempotent"],
            "Idempotency key": ["idempotency key", "idempotency-key", "header", "uuid", "token", "request id"],
            "Network retries": ["retry", "timeout", "duplicate", "network", "at-least-once"],
            "Database uniqueness": ["unique", "constraint", "transaction", "persist", "store", "cache response"],
            "Status codes": ["200", "201", "409", "422", "status", "replay"],
        },
        follow_ups=[
            "How long should you retain idempotency keys, and what happens if a client reuses the same key with a different payload?",
        ],
        hints=[
            "Consider what happens when the server processes a POST, succeeds, and the response times out before reaching the client.",
            "Client-generated keys paired with a unique constraint in the DB prevent double execution.",
        ],
        ideal_outline=(
            "GET/PUT/DELETE are idempotent; POST is generally not. For non-idempotent writes like payments, "
            "require a client-supplied `Idempotency-Key` header stored with a unique DB constraint alongside "
            "the cached response so retries safely replay the original outcome."
        ),
        supports_code=False,
    ),
    Question(
        id="be-easy-2",
        role="backend_engineer",
        topic="SQL & Indexing",
        difficulty="easy",
        prompt=(
            "How do database indexes speed up reads, why do they slow down writes, and how would "
            "you decide what columns belong in a composite index?"
        ),
        key_concepts=["B-Tree structure", "Write amplification", "Leftmost prefix rule", "Selectivity / cardinality", "EXPLAIN query plan"],
        concept_keywords={
            "B-Tree structure": ["b-tree", "btree", "tree", "log n", "lookup", "sorted", "hash index"],
            "Write amplification": ["write", "insert", "update", "delete", "overhead", "storage", "maintenance"],
            "Leftmost prefix rule": ["leftmost", "prefix", "order", "composite", "equality", "range"],
            "Selectivity / cardinality": ["selectivity", "cardinality", "distinct", "distribution"],
            "EXPLAIN query plan": ["explain", "analyze", "seq scan", "full table", "query plan", "index scan"],
        },
        follow_ups=[
            "Why might PostgreSQL still choose a sequential scan even when an index exists on the filtered column?",
        ],
        hints=[
            "In a composite index `(a, b)`, can the database use it efficiently if you only filter on `b`?",
            "Think about equality filters before range filters.",
        ],
        ideal_outline=(
            "B-Tree indexes keep sorted pointers so lookups run in O(log n) instead of full scans, at the cost of "
            "extra disk and index maintenance on inserts/updates/deletes. For composite indexes, apply the leftmost "
            "prefix rule, put equality columns before range columns, favor high selectivity, and verify with EXPLAIN ANALYZE."
        ),
        supports_code=False,
    ),
    Question(
        id="be-med-1",
        role="backend_engineer",
        topic="Caching Strategies",
        difficulty="medium",
        prompt=(
            "Compare cache-aside, write-through, and write-behind caching patterns. What are the "
            "biggest risks with caching (stampede, stale data, hot keys) and how do you mitigate them?"
        ),
        key_concepts=["Cache-aside vs Write-through", "Write-behind risks", "Cache stampede", "Invalidation & TTL", "Hot keys"],
        concept_keywords={
            "Cache-aside vs Write-through": ["cache-aside", "lazy", "write-through", "write through"],
            "Write-behind risks": ["write-behind", "write-back", "async", "data loss", "durability"],
            "Cache stampede": ["stampede", "thundering herd", "mutex", "lock", "singleflight", "jitter"],
            "Invalidation & TTL": ["ttl", "invalidat", "stale", "evict", "delete"],
            "Hot keys": ["hot key", "hotkey", "shard", "local cache", "replica", "penetration", "bloom"],
        },
        follow_ups=[
            "In cache-aside, should you update the cache or delete the cache key on a database write, and why?",
        ],
        hints=[
            "What happens when a wildly popular cache entry expires and 10,000 requests miss simultaneously?",
            "Add randomized jitter to TTLs and consider request coalescing.",
        ],
        ideal_outline=(
            "Cache-aside loads on miss and deletes on write; write-through writes synchronously to cache+DB; "
            "write-behind writes asynchronously (fast but risks loss). Mitigate stampedes with locking/singleflight "
            "and TTL jitter, prevent stale reads with delete-on-write/TTL, and handle hot keys with local caches or replicas."
        ),
        supports_code=False,
    ),
    Question(
        id="be-med-2",
        role="backend_engineer",
        topic="Transactions & Concurrency",
        difficulty="medium",
        prompt=(
            "Two users try to book the last seat on a flight at the exact same millisecond. "
            "Walk through how you prevent double-booking at the database level using isolation levels or locking."
        ),
        key_concepts=["Optimistic vs pessimistic locking", "SELECT FOR UPDATE", "Isolation levels", "Atomic conditional update", "Deadlock handling"],
        concept_keywords={
            "Optimistic vs pessimistic locking": ["optimistic", "pessimistic", "version", "compare-and-swap", "cas"],
            "SELECT FOR UPDATE": ["for update", "row lock", "row-level", "lock"],
            "Isolation levels": ["serializable", "repeatable read", "read committed", "isolation", "phantom"],
            "Atomic conditional update": ["where", "seats > 0", "atomic", "rows affected", "constraint"],
            "Deadlock handling": ["deadlock", "retry", "timeout", "lock order"],
        },
        follow_ups=[
            "How would you handle the case where the user reserves a seat, takes 5 minutes to pay, and then abandons checkout?",
        ],
        hints=[
            "Compare a version-checked update (optimistic) with `SELECT ... FOR UPDATE` (pessimistic).",
            "Don't forget DB-level constraints as a final safety net.",
        ],
        ideal_outline=(
            "Use an atomic conditional `UPDATE ... SET status='booked' WHERE id=? AND status='available'`, "
            "pessimistic row locking (`SELECT ... FOR UPDATE`), or optimistic locking with a `version` column. "
            "Back it with a unique constraint and understand isolation anomalies (`READ COMMITTED` vs `SERIALIZABLE`) plus retry logic."
        ),
        supports_code=False,
    ),
    Question(
        id="be-hard-1",
        role="backend_engineer",
        topic="Distributed Transactions & Outbox",
        difficulty="hard",
        prompt=(
            "When an Order Service saves an order in PostgreSQL and must publish an `OrderCreated` "
            "event to Kafka, why is doing both sequentially unreliable? How does the Transactional "
            "Outbox pattern solve this?"
        ),
        key_concepts=["Dual-write problem", "Outbox table atomicity", "CDC / polling relay", "At-least-once delivery", "Idempotent consumers"],
        concept_keywords={
            "Dual-write problem": ["dual write", "dual-write", "partial failure", "inconsistent", "2pc", "two-phase"],
            "Outbox table atomicity": ["outbox", "same transaction", "acid", "atomic"],
            "CDC / polling relay": ["cdc", "debezium", "polling", "relay", "worker", "wal", "log"],
            "At-least-once delivery": ["at-least-once", "at least once", "duplicate", "guarantee"],
            "Idempotent consumers": ["idempotent", "dedup", "event id", "consumer", "offset"],
        },
        follow_ups=[
            "How does a Saga pattern differ from the Outbox pattern, and when do they work together?",
        ],
        hints=[
            "Consider what happens if the DB commit succeeds and the process crashes right before Kafka acks.",
            "Write the event into a table inside the exact same DB transaction as the order.",
        ],
        ideal_outline=(
            "Writing to DB and Kafka separately is the dual-write problem—either can fail independently. "
            "Transactional Outbox inserts the domain row and event row in one ACID transaction. A relay (polling "
            "or CDC like Debezium) publishes to Kafka with at-least-once semantics, so consumers must be idempotent."
        ),
        supports_code=False,
    ),

    # --- SYSTEM DESIGN ---
    Question(
        id="sd-easy-1",
        role="system_design",
        topic="URL Shortener",
        difficulty="easy",
        prompt=(
            "Design a URL shortener like bit.ly. Cover API endpoints, short-code generation "
            "(handling collisions), storage choice, redirects (301 vs 302), and caching."
        ),
        key_concepts=["Base62 / hash collision handling", "Read-heavy architecture", "301 vs 302 redirect", "Caching layer", "Analytics / rate limiting"],
        concept_keywords={
            "Base62 / hash collision handling": ["base62", "base 62", "hash", "collision", "counter", "uuid", "md5", "sha", "snowflake"],
            "Read-heavy architecture": ["read-heavy", "read heavy", "ratio", "qps", "scale", "replica"],
            "301 vs 302 redirect": ["301", "302", "permanent", "temporary", "redirect", "analytics"],
            "Caching layer": ["redis", "cache", "cdn", "lru", "ttl"],
            "Analytics / rate limiting": ["analytics", "click", "rate limit", "expiration", "abuse", "ttl"],
        },
        follow_ups=[
            "If you use 301 permanent redirects for speed, what trade-off do you make for click analytics?",
        ],
        hints=[
            "A 7-character Base62 code yields 62^7 ≈ 3.5 trillion unique URLs.",
            "Remember to distinguish between permanent (browser-cached) and temporary redirects.",
        ],
        ideal_outline=(
            "Read-heavy system (~100:1 reads to writes). Generate unique short codes via Base62 encoding of a "
            "distributed ID/counter (or hash + collision retry). Store mappings in a KV/NoSQL or sharded SQL DB, "
            "cache hot URLs in Redis, and weigh 301 (faster, cached) vs 302 (accurate analytics)."
        ),
        supports_code=False,
    ),
    Question(
        id="sd-med-1",
        role="system_design",
        topic="Notification Service",
        difficulty="medium",
        prompt=(
            "Design a scalable notification system supporting email, SMS, and push notifications "
            "for millions of users. Address async queues, provider failures, retries, deduplication, and user preferences."
        ),
        key_concepts=["Message queues / workers", "Provider adapters & failover", "Retries with backoff & DLQ", "Deduplication & rate limits", "User preferences & templates"],
        concept_keywords={
            "Message queues / workers": ["queue", "kafka", "sqs", "rabbitmq", "worker", "async", "fan-out", "fanout"],
            "Provider adapters & failover": ["provider", "twilio", "ses", "fcm", "apns", "failover", "vendor"],
            "Retries with backoff & DLQ": ["retry", "backoff", "exponential", "dlq", "dead letter"],
            "Deduplication & rate limits": ["dedup", "idempot", "rate limit", "throttle", "priority"],
            "User preferences & templates": ["preference", "opt-out", "unsubscribe", "template", "timezone", "audit"],
        },
        follow_ups=[
            "How would you ensure critical OTP/password-reset notifications aren't starved behind a massive marketing blast?",
        ],
        hints=[
            "Decouple ingestion from slow third-party providers using separate queues per channel and priority.",
            "Think about exponential backoff, dead-letter queues, and checking opt-out settings before sending.",
        ],
        ideal_outline=(
            "Ingestion API validates payloads, checks user preferences/rate limits, and enqueues messages into "
            "channel/priority queues (e.g., Kafka/SQS). Stateless workers render templates and call provider adapters "
            "with failover, exponential backoff retries, DLQs, deduplication keys, and delivery logs."
        ),
        supports_code=False,
    ),
    Question(
        id="sd-med-2",
        role="system_design",
        topic="Real-Time Chat / Messaging",
        difficulty="medium",
        prompt=(
            "Design a 1-on-1 and small-group chat system (like WhatsApp or Slack). Explain connection "
            "management, message ordering, offline delivery, persistence, and read receipts."
        ),
        key_concepts=["WebSockets & gateway", "Presence & routing", "Message ordering / IDs", "Offline storage & sync", "Sharding / fanout"],
        concept_keywords={
            "WebSockets & gateway": ["websocket", "long polling", "sse", "gateway", "persistent connection"],
            "Presence & routing": ["presence", "heartbeat", "online", "session", "redis", "pub/sub", "routing"],
            "Message ordering / IDs": ["order", "snowflake", "lamport", "sequence", "timestamp", "cursor"],
            "Offline storage & sync": ["offline", "push", "sync", "inbox", "store", "cassandra", "dynamodb", "read receipt"],
            "Sharding / fanout": ["shard", "partition", "group", "fanout", "fan-out"],
        },
        follow_ups=[
            "Why are wall-clock timestamps from clients unreliable for ordering messages in a group chat?",
        ],
        hints=[
            "Maintain stateful WebSocket gateways and map `user_id -> gateway_node` in Redis/service registry.",
            "Think about server-assigned monotonic/snowflake IDs per conversation.",
        ],
        ideal_outline=(
            "Stateful WebSocket gateways hold connections, with a presence/session registry routing messages across "
            "nodes via pub/sub or RPC. Assign per-conversation sequence or Snowflake IDs for ordering, persist to "
            "a partitioned KV/wide-column store (Cassandra/DynamoDB), and trigger push notifications for offline users."
        ),
        supports_code=False,
    ),
    Question(
        id="sd-hard-1",
        role="system_design",
        topic="Global Distributed Search / Feed",
        difficulty="hard",
        prompt=(
            "Design a social media home feed for 100M daily active users where some celebrities have "
            "50M followers. Compare fan-out-on-write vs fan-out-on-read and explain your hybrid architecture, "
            "storage, ranking, and failure handling."
        ),
        key_concepts=["Fan-out-on-write vs read", "Celebrity hybrid approach", "Timeline cache & pagination", "Ranking / ML scoring", "Consistency & resilience"],
        concept_keywords={
            "Fan-out-on-write vs read": ["fan-out", "fanout", "push", "pull", "write", "read"],
            "Celebrity hybrid approach": ["celebrity", "hybrid", "hot", "threshold", "merge"],
            "Timeline cache & pagination": ["cache", "redis", "cursor", "pagination", "post id", "hydrat"],
            "Ranking / ML scoring": ["rank", "score", "relevance", "feature", "ml", "personaliz"],
            "Consistency & resilience": ["eventual", "degrad", "fallback", "backpressure", "shard", "monitor"],
        },
        follow_ups=[
            "How would you keep feed latency low if the ML ranking service experiences a timeout spike?",
        ],
        hints=[
            "Pushing a celebrity post to 50M timelines on write destroys write throughput.",
            "Pull celebrity posts at read time and merge them with pre-computed follower feeds.",
        ],
        ideal_outline=(
            "Use hybrid fan-out: push post IDs into Redis/timeline caches on write for normal accounts, and pull "
            "on read for high-follower celebrities, merging at read time. Hydrate post/author data separately, "
            "use cursor-based pagination, rank candidates with an ML service, and fall back to chronological feeds on degradation."
        ),
        supports_code=False,
    ),
    Question(
        id="sd-hard-2",
        role="system_design",
        topic="Consistent Hashing & Sharding",
        difficulty="hard",
        prompt=(
            "Explain how consistent hashing minimizes data movement when nodes are added or removed "
            "in a distributed cache. Address virtual nodes, hotspots, replication, and rebalancing."
        ),
        key_concepts=["Hash ring & O(K/N) remap", "Virtual nodes", "Hotspot mitigation", "Replication factor", "Rebalancing & node failure"],
        concept_keywords={
            "Hash ring & O(K/N) remap": ["ring", "circle", "clockwise", "modulo", "remap", "k/n", "minimal"],
            "Virtual nodes": ["virtual", "vnode", "uniform", "skew", "balance"],
            "Hotspot mitigation": ["hotspot", "hot key", "heterogeneous", "weight", "load"],
            "Replication factor": ["replica", "replication", "quorum", "next n", "fault tolerance"],
            "Rebalancing & node failure": ["rebalance", "failure", "heartbeat", "gossip", "health", "hinted handoff"],
        },
        follow_ups=[
            "In modulo hashing `hash(key) % N`, what fraction of keys move when N grows from 10 to 11? Compare with consistent hashing.",
        ],
        hints=[
            "Picture keys and nodes placed on the same circular integer space.",
            "Virtual nodes smooth out uneven distributions and let bigger machines carry more weight.",
        ],
        ideal_outline=(
            "Consistent hashing maps nodes and keys onto a ring; each key goes to the next node clockwise. "
            "Adding/removing a node only remaps ~K/N keys instead of nearly all keys under modulo hashing. "
            "Virtual nodes improve balance and handle heterogeneous capacity. Replicate keys across N distinct physical nodes."
        ),
        supports_code=False,
    ),

    # --- PYTHON ENGINEER ---
    Question(
        id="py-easy-1",
        role="python_engineer",
        topic="Mutability & Core Data Model",
        difficulty="easy",
        prompt=(
            "Explain the classic Python mutable default argument bug (`def append_item(x, items=[]):`). "
            "Why does it happen, how do you fix it, and how does it relate to `is` vs `==` and copying?"
        ),
        key_concepts=["Definition-time evaluation", "Sentinel None fix", "Object identity vs equality", "Shallow vs deep copy", "Mutability"],
        concept_keywords={
            "Definition-time evaluation": ["definition", "import time", "once", "same list", "shared", "evaluated"],
            "Sentinel None fix": ["none", "if items is none", "sentinel", "new list"],
            "Object identity vs equality": [" is ", "==", "identity", "equality", "id(", "memory address"],
            "Shallow vs deep copy": ["shallow", "deep copy", "deepcopy", "copy", "reference", "nested"],
            "Mutability": ["mutable", "immutable", "list", "dict", "tuple", "set"],
        },
        follow_ups=[
            "Where in Python might someone encounter the exact same shared-mutable-default issue in dataclasses?",
        ],
        hints=[
            "Default argument expressions are evaluated when `def` executes, not on each function call.",
            "Mention `field(default_factory=list)` for dataclasses as a bonus insight.",
        ],
        ideal_outline=(
            "Default arguments are evaluated once at function definition time and reused across calls. "
            "Fix using `items=None` and initializing `items = [] if items is None else items` inside the body. "
            "Contrast `is` (object identity) with `==` (value equality), and note shallow vs deep copying for nested mutables."
        ),
        supports_code=False,
    ),
    Question(
        id="py-med-1",
        role="python_engineer",
        topic="Generators & Iterators",
        difficulty="medium",
        prompt=(
            "How do Python generators and iterators work under the hood? Explain lazy evaluation, "
            "memory benefits for processing large files, and when a list comprehension is actually better."
        ),
        key_concepts=["Iterator protocol (__iter__/__next__)", "yield & frame suspension", "Lazy evaluation / O(1) memory", "Exhaustion (single-use)", "When to prefer lists"],
        concept_keywords={
            "Iterator protocol (__iter__/__next__)": ["__iter__", "__next__", "stopiteration", "iterator protocol", "iterable"],
            "yield & frame suspension": ["yield", "suspend", "resume", "state", "generator"],
            "Lazy evaluation / O(1) memory": ["lazy", "memory", "stream", "on demand", "o(1)", "large file"],
            "Exhaustion (single-use)": ["exhaust", "once", "single pass", "reuse", "empty"],
            "When to prefer lists": ["index", "len(", "multiple pass", "random access", "sort", "small"],
        },
        follow_ups=[
            "How do `yield from` and `itertools` help you build composable streaming pipelines?",
        ],
        hints=[
            "Compare returning a full list of 10M log lines with yielding one line at a time.",
            "Generators don't support indexing or `len()`, and they exhaust after one pass.",
        ],
        ideal_outline=(
            "Iterators implement `__iter__` and `__next__` (raising `StopIteration`). Generators use `yield` to "
            "suspend and resume execution frames lazily, keeping O(1) memory for huge/infinite streams. "
            "Prefer lists when you need random access, `len()`, sorting, or repeated iteration."
        ),
        supports_code=False,
    ),
    Question(
        id="py-med-2",
        role="python_engineer",
        topic="GIL, Threading, Multiprocessing & Asyncio",
        difficulty="medium",
        prompt=(
            "Explain Python's Global Interpreter Lock (GIL) and how you choose between `threading`, "
            "`multiprocessing`, and `asyncio` for CPU-bound vs I/O-bound workloads."
        ),
        key_concepts=["GIL & reference counting", "I/O-bound vs CPU-bound", "asyncio event loop", "multiprocessing trade-offs", "Native extensions / free-threaded"],
        concept_keywords={
            "GIL & reference counting": ["gil", "global interpreter lock", "reference count", "mutex", "bytecode", "one thread"],
            "I/O-bound vs CPU-bound": ["i/o", "io-bound", "io bound", "cpu-bound", "cpu bound", "network", "disk"],
            "asyncio event loop": ["asyncio", "event loop", "coroutine", "await", "non-blocking", "cooperative", "single thread"],
            "multiprocessing trade-offs": ["multiprocessing", "process", "ipc", "pickle", "memory overhead", "multi-core"],
            "Native extensions / free-threaded": ["numpy", "c extension", "release", "free-threaded", "3.13", "3.14", "nogil"],
        },
        follow_ups=[
            "What happens if you run a slow synchronous `time.sleep(5)` or heavy loop directly inside an `async def` coroutine?",
        ],
        hints=[
            "Distinguish blocking the event loop vs yielding with `await`.",
            "Mention C extensions like NumPy releasing the GIL and IPC/serialization costs in `multiprocessing`.",
        ],
        ideal_outline=(
            "The GIL ensures only one thread executes Python bytecode at a time (protecting CPython's memory/refcounting). "
            "Use `asyncio` or `threading` for I/O-bound work (GIL released on I/O); use `multiprocessing` (or C extensions "
            "that release the GIL) for CPU-bound parallelism, noting IPC/memory/pickle overhead."
        ),
        supports_code=False,
    ),
    Question(
        id="py-hard-1",
        role="python_engineer",
        topic="Decorators, Descriptors & Context Managers",
        difficulty="hard",
        prompt=(
            "Design a reusable Python retry decorator supporting exponential backoff, jitter, "
            "specific exception types, and both sync and async functions. Explain `functools.wraps` "
            "and pitfalls to avoid."
        ),
        key_concepts=["Parameterized decorator", "functools.wraps metadata", "Sync & async support", "Backoff, jitter & exception filtering", "Typing / edge cases"],
        concept_keywords={
            "Parameterized decorator": ["nested", "closure", "factory", "decorator", "max_retries", "attempts"],
            "functools.wraps metadata": ["wraps", "functools", "__name__", "__doc__", "metadata", "signature"],
            "Sync & async support": ["iscoroutinefunction", "inspect", "async", "await", "coroutine"],
            "Backoff, jitter & exception filtering": ["backoff", "exponential", "jitter", "except", "tuple", "raise"],
            "Typing / edge cases": ["paramSpec", "paramspec", "typevar", "typing", "last exception", "max delay", "non-retryable"],
        },
        follow_ups=[
            "Why should you be careful about catching bare `Exception` inside a retry decorator?",
        ],
        hints=[
            "A decorator that takes arguments needs an outer factory returning the actual decorator.",
            "Use `inspect.iscoroutinefunction(func)` to return an `async def` wrapper when needed.",
        ],
        ideal_outline=(
            "Build a 3-layer factory `retry(max_attempts, exceptions, base_delay, jitter)`. Preserve metadata with "
            "`@functools.wraps`, inspect whether `func` is a coroutine function to dispatch sync vs async wrappers, "
            "sleep with capped exponential backoff + jitter, only catch configured transient exceptions, and re-raise on exhaustion."
        ),
        supports_code=True,
    ),

    # --- ML / AI ENGINEER ---
    Question(
        id="ml-easy-1",
        role="ml_engineer",
        topic="Bias-Variance & Overfitting",
        difficulty="easy",
        prompt=(
            "Explain the bias-variance trade-off. How do you diagnose overfitting vs underfitting "
            "from training and validation metrics, and what concrete steps fix each?"
        ),
        key_concepts=["Bias vs variance definitions", "Train/val diagnostic gap", "Regularization & dropout", "Data & feature fixes", "Cross-validation"],
        concept_keywords={
            "Bias vs variance definitions": ["bias", "variance", "underfit", "overfit", "complexity"],
            "Train/val diagnostic gap": ["train", "validation", "gap", "loss", "learning curve", "high error"],
            "Regularization & dropout": ["l1", "l2", "regularization", "dropout", "weight decay", "early stopping", "pruning"],
            "Data & feature fixes": ["more data", "augment", "feature", "noise", "ensemble", "bagging"],
            "Cross-validation": ["cross-validation", "k-fold", "holdout", "leakage", "test set"],
        },
        follow_ups=[
            "Why might adding more training data fail to help a severely underfitting model?",
        ],
        hints=[
            "High train error + high val error points to high bias; low train error + high val error points to high variance.",
            "Consider both model complexity and data/regularization techniques.",
        ],
        ideal_outline=(
            "Bias is error from overly simple assumptions (underfitting); variance is sensitivity to training noise "
            "(overfitting). Diagnose via train vs validation learning curves. Fix high bias with richer features/models; "
            "fix high variance with more data, L1/L2 regularization, dropout, early stopping, or bagging. Validate with k-fold CV."
        ),
        supports_code=False,
    ),
    Question(
        id="ml-med-1",
        role="ml_engineer",
        topic="Evaluation Metrics & Imbalanced Data",
        difficulty="medium",
        prompt=(
            "You're building a fraud detection classifier where only 0.5% of transactions are fraudulent. "
            "Why is accuracy misleading? Compare precision, recall, F1, ROC-AUC, and PR-AUC, and explain threshold tuning."
        ),
        key_concepts=["Accuracy paradox", "Precision vs recall", "PR-AUC vs ROC-AUC", "Threshold tuning & cost", "Imbalance handling"],
        concept_keywords={
            "Accuracy paradox": ["99.5", "accuracy", "misleading", "imbalance", "majority", "predict negative"],
            "Precision vs recall": ["precision", "recall", "f1", "false positive", "false negative"],
            "PR-AUC vs ROC-AUC": ["pr-auc", "precision-recall", "roc", "auc", "true negative"],
            "Threshold tuning & cost": ["threshold", "cost", "business", "trade-off", "tradeoff", "calibration"],
            "Imbalance handling": ["class weight", "oversampl", "undersampl", "smote", "focal loss", "stratified"],
        },
        follow_ups=[
            "How would you handle data leakage if you decided to apply oversampling (like SMOTE) before cross-validation?",
        ],
        hints=[
            "A model that always predicts 'not fraud' achieves 99.5% accuracy!",
            "ROC-AUC looks overly optimistic when true negatives dominate; PR-AUC focuses on the positive class.",
        ],
        ideal_outline=(
            "Always predicting negative gives 99.5% accuracy with 0 recall. Precision measures true frauds among flags; "
            "recall measures frauds caught. Prefer PR-AUC over ROC-AUC for severe imbalance because TN doesn't inflate it. "
            "Tune decision thresholds by false-positive vs false-negative business cost, and use class weights or in-fold resampling."
        ),
        supports_code=False,
    ),
    Question(
        id="ml-med-2",
        role="ml_engineer",
        topic="RAG & Vector Search",
        difficulty="medium",
        prompt=(
            "Explain how a production Retrieval-Augmented Generation (RAG) pipeline works end-to-end. "
            "Cover chunking, embeddings, hybrid search, reranking, and how you evaluate retrieval vs generation quality."
        ),
        key_concepts=["Chunking strategy", "Embeddings & vector DB", "Hybrid search (BM25 + dense)", "Reranking & context window", "Evaluation metrics"],
        concept_keywords={
            "Chunking strategy": ["chunk", "overlap", "token", "semantic", "metadata", "split"],
            "Embeddings & vector DB": ["embedding", "vector", "cosine", "hnsw", "faiss", "ann", "index"],
            "Hybrid search (BM25 + dense)": ["hybrid", "bm25", "keyword", "lexical", "dense", "sparse", "rrf"],
            "Reranking & context window": ["rerank", "cross-encoder", "top-k", "context", "citation", "prompt"],
            "Evaluation metrics": ["recall@k", "mrr", "ndcg", "faithfulness", "hallucination", "grounded", "eval"],
        },
        follow_ups=[
            "When would you choose fine-tuning over RAG, and when should you combine both?",
        ],
        hints=[
            "Dense embeddings can miss exact IDs, acronyms, or SKUs—think about combining lexical and vector search.",
            "Measure retrieval (Recall@K, MRR) separately from generation (faithfulness, groundedness).",
        ],
        ideal_outline=(
            "Offline: parse documents, chunk with overlap + metadata, embed, and store in a vector index (HNSW/ANN). "
            "Online: combine BM25 + dense retrieval (hybrid via RRF), rerank with a cross-encoder, inject top chunks "
            "with citations into the prompt. Evaluate retrieval (Recall@K, NDCG) independently from generation faithfulness."
        ),
        supports_code=False,
    ),
    Question(
        id="ml-hard-1",
        role="ml_engineer",
        topic="LLM Serving & Latency Optimization",
        difficulty="hard",
        prompt=(
            "You need to serve a 7B–70B parameter LLM with low Time-To-First-Token (TTFT) and high "
            "throughput under spiky traffic. Explain KV cache, continuous batching, quantization, "
            "and speculative decoding."
        ),
        key_concepts=["KV cache & PagedAttention", "Continuous batching", "Quantization (INT8/FP8/AWQ)", "TTFT vs TPOT metrics", "Speculative decoding / prefix cache"],
        concept_keywords={
            "KV cache & PagedAttention": ["kv cache", "pagedattention", "vllm", "memory", "key-value", "fragmentation"],
            "Continuous batching": ["continuous batch", "dynamic batch", "iteration", "in-flight", "throughput"],
            "Quantization (INT8/FP8/AWQ)": ["quantiz", "int8", "int4", "fp8", "awq", "gptq", "vram"],
            "TTFT vs TPOT metrics": ["ttft", "tpot", "prefill", "decode", "time to first token", "latency"],
            "Speculative decoding / prefix cache": ["speculative", "draft", "prefix cach", "tensor parallel", "streaming"],
        },
        follow_ups=[
            "Why is the prefill phase usually compute-bound while the decode phase is memory-bandwidth-bound?",
        ],
        hints=[
            "Separate the two phases of autoregressive generation: prefill vs token-by-token decode.",
            "Mention KV-cache memory growth and paging (e.g., vLLM / PagedAttention).",
        ],
        ideal_outline=(
            "Optimize prefill (compute-bound, drives TTFT) and decode (memory-bandwidth-bound, drives TPOT). "
            "Use KV caching with PagedAttention to cut VRAM fragmentation, continuous/iteration-level batching for high "
            "throughput, INT8/FP8/INT4 quantization to reduce memory bandwidth, plus prefix caching or speculative decoding."
        ),
        supports_code=False,
    ),
    # --- Extra Pure Theory & Practical Coding Questions for Balanced 6-Q Random Mix ---
    Question(
        id="swe-theory-1",
        role="software_engineer",
        topic="Hash Tables vs Balanced Trees",
        difficulty="easy",
        prompt=(
            "Compare hash tables and balanced binary search trees (BSTs). When would you choose "
            "one over the other, and what happens during hash collisions?"
        ),
        key_concepts=["O(1) vs O(log n)", "Ordering & range queries", "Hash collisions", "Chaining vs open addressing", "Worst-case resizing"],
        concept_keywords={
            "O(1) vs O(log n)": ["o(1)", "o(log n)", "constant", "logarithmic"],
            "Ordering & range queries": ["order", "sorted", "range", "min", "max", "prefix"],
            "Hash collisions": ["collision", "load factor", "hash function"],
            "Chaining vs open addressing": ["chaining", "open addressing", "linear probing", "linked list"],
            "Worst-case resizing": ["resize", "rehash", "o(n)", "amortized", "worst case"],
        },
        follow_ups=[
            "Why does a high load factor degrade hash table performance, and when should you resize?",
        ],
        hints=[
            "Think about whether you need range queries or sorted iteration.",
            "Compare average O(1) lookup with guaranteed O(log n) worst-case lookup.",
        ],
        ideal_outline=(
            "Hash tables offer O(1) average lookup/insert with no ordering; balanced BSTs offer guaranteed O(log n) "
            "worst-case plus sorted order and range queries. Handle collisions via chaining or open addressing and "
            "rehash when load factor exceeds a threshold."
        ),
        supports_code=False,
    ),
    Question(
        id="swe-theory-2",
        role="software_engineer",
        topic="Processes, Threads & Memory",
        difficulty="medium",
        prompt=(
            "Explain the difference between a process and a thread. How do they share memory, "
            "what causes race conditions or deadlocks, and how do you prevent them?"
        ),
        key_concepts=["Address space isolation", "Shared heap vs stack", "Race conditions", "Deadlocks & Coffman", "Mutex / lock ordering"],
        concept_keywords={
            "Address space isolation": ["process", "isolated", "address space", "ipc", "virtual memory"],
            "Shared heap vs stack": ["thread", "shared memory", "heap", "stack", "lightweight"],
            "Race conditions": ["race condition", "critical section", "atomic", "data race"],
            "Deadlocks & Coffman": ["deadlock", "circular wait", "hold and wait", "starvation"],
            "Mutex / lock ordering": ["mutex", "lock", "semaphore", "lock ordering", "timeout"],
        },
        follow_ups=[
            "What is the difference between a mutex and a semaphore in practice?",
        ],
        hints=[
            "Processes have separate memory spaces; threads inside one process share the heap but have separate stacks.",
            "Mention consistent lock acquisition ordering to break circular wait.",
        ],
        ideal_outline=(
            "Processes are isolated OS instances communicating via IPC; threads share the same heap/address space "
            "with private stacks, enabling fast context switches but risking race conditions and deadlocks. "
            "Prevent issues with mutexes/atomics, consistent lock ordering, and timeouts."
        ),
        supports_code=False,
    ),
    Question(
        id="py-theory-1",
        role="python_engineer",
        topic="Memory Management & GC",
        difficulty="medium",
        prompt=(
            "How does CPython manage memory under the hood? Explain reference counting, "
            "circular references, the cyclic garbage collector, and why memory leaks still happen in Python."
        ),
        key_concepts=["Reference counting", "Circular references", "Generational GC", "weakref / del", "Common leak sources"],
        concept_keywords={
            "Reference counting": ["reference count", "refcount", "sys.getrefcount", "zero"],
            "Circular references": ["cycle", "circular", "self-reference"],
            "Generational GC": ["gc", "garbage collector", "generation", "gen 0", "mark"],
            "weakref / del": ["weakref", "context manager", "close", "__del__"],
            "Common leak sources": ["global", "cache", "lru_cache", "closure", "unbounded", "listener"],
        },
        follow_ups=[
            "How can `@functools.lru_cache` accidentally cause a memory leak on an instance method?",
        ],
        hints=[
            "Reference counting frees objects immediately when refcount hits 0, except when objects form a cycle.",
            "Python's generational GC tracks container objects across 3 generations to break cycles.",
        ],
        ideal_outline=(
            "CPython primarily uses reference counting for immediate deallocation, paired with a generational cyclic GC "
            "for container reference cycles. Leaks still happen from unbounded global caches, lingering closures, "
            "and forgotten references (mitigate with `weakref` or bounded caches)."
        ),
        supports_code=False,
    ),
    Question(
        id="py-theory-2",
        role="python_engineer",
        topic="OOP, Dunder Methods & Typing",
        difficulty="easy",
        prompt=(
            "Compare Python's `@dataclass`, `NamedTuple`, and regular classes. When would you "
            "use `__slots__`, and how does structural typing (`Protocol`) differ from inheritance?"
        ),
        key_concepts=["dataclass vs NamedTuple", "Mutability & memory", "__slots__ benefits", "Protocol duck typing", "ABC vs Protocol"],
        concept_keywords={
            "dataclass vs NamedTuple": ["dataclass", "namedtuple", "tuple", "boilerplate", "frozen"],
            "Mutability & memory": ["immutable", "mutable", "hashable", "dict", "memory"],
            "__slots__ benefits": ["__slots__", "slots", "attribute", "ram", "overhead"],
            "Protocol duck typing": ["protocol", "structural", "duck typing", "typing"],
            "ABC vs Protocol": ["abc", "abstract", "inheritance", "nominal", "interface"],
        },
        follow_ups=[
            "What trade-off do you accept when adding `__slots__` to a Python class?",
        ],
        hints=[
            "`NamedTuple` is immutable and tuple-backed; `@dataclass(frozen=True)` also gives immutability with richer defaults.",
            "`Protocol` enables static duck typing without forcing subclasses to inherit.",
        ],
        ideal_outline=(
            "`NamedTuple` is compact and immutable; `@dataclass` removes boilerplate and supports defaults/frozen mode. "
            "`__slots__` eliminates per-instance `__dict__` to save memory at the cost of dynamic attributes. "
            "`Protocol` defines structural interfaces without inheritance coupling, unlike `ABC`."
        ),
        supports_code=False,
    ),
    Question(
        id="py-code-1",
        role="python_engineer",
        topic="Strings & Two Pointers",
        difficulty="easy",
        prompt=(
            "Write a Python function `is_palindrome(s)` that returns `True` if `s` is a palindrome "
            "ignoring case and non-alphanumeric characters, and `False` otherwise."
        ),
        key_concepts=["Two pointers / slice", "Case normalization", "Alphanumeric filtering", "O(n) time", "Edge cases"],
        concept_keywords={
            "Two pointers / slice": ["two pointer", "left", "right", "[::-1]", "reverse"],
            "Case normalization": ["lower", "casefold"],
            "Alphanumeric filtering": ["isalnum", "isalpha", "regex", "filter"],
            "O(n) time": ["o(n)", "linear"],
            "Edge cases": ["empty", "single", "punctuation", "space"],
        },
        follow_ups=[],
        hints=[
            "Filter characters using `ch.isalnum()` and lowercase them before comparing.",
        ],
        ideal_outline=(
            "Normalize with `ch.lower()` for `ch.isalnum()` or scan from both ends with two pointers for O(n) time, O(1) extra space."
        ),
        supports_code=True,
        expected_complexity="O(n) time, O(1) extra space",
    ),
    Question(
        id="be-code-1",
        role="backend_engineer",
        topic="URL Parsing Utility",
        difficulty="easy",
        prompt=(
            "Write a Python function `parse_query_params(query)` that parses a query string like "
            "`'page=2&sort=asc&tag=python'` into a dictionary `{'page': '2', 'sort': 'asc', 'tag': 'python'}` "
            "(ignore empty pairs)."
        ),
        key_concepts=["Splitting pairs", "Key=value parsing", "Empty segments", "Edge cases"],
        concept_keywords={
            "Splitting pairs": ["split", "&"],
            "Key=value parsing": ["=", "split('=', 1)", "dict"],
            "Empty segments": ["empty", "strip", "if not"],
            "Edge cases": ["missing =", "multiple =", "empty string"],
        },
        follow_ups=[],
        hints=[
            "Split on `&` first, skip empty pieces, and use `split('=', 1)` so values containing `=` aren't broken.",
        ],
        ideal_outline=(
            "Strip leading `?`, split on `&`, skip empty parts, and split each pair on `=` with maxsplit=1 to build the dict."
        ),
        supports_code=True,
        expected_complexity="O(n) time, O(n) space",
    ),
    Question(
        id="be-code-2",
        role="backend_engineer",
        topic="Sliding Window Counter",
        difficulty="medium",
        prompt=(
            "Write a Python function `count_recent_requests(timestamps, now, window)` that returns "
            "how many timestamps fall within the inclusive window `[now - window, now]`."
        ),
        key_concepts=["Window boundary check", "Inclusive range", "Time complexity", "Edge cases"],
        concept_keywords={
            "Window boundary check": ["now - window", "<=", ">="],
            "Inclusive range": ["inclusive", "between"],
            "Time complexity": ["o(n)", "o(log n)", "bisect"],
            "Edge cases": ["empty", "future", "window 0"],
        },
        follow_ups=[],
        hints=[
            "Count each timestamp `ts` where `now - window <= ts <= now`.",
        ],
        ideal_outline=(
            "Count timestamps satisfying `now - window <= ts <= now` in O(n) (or O(log n) with `bisect` if sorted)."
        ),
        supports_code=True,
        expected_complexity="O(n) time, O(1) space",
    ),
    Question(
        id="ml-theory-1",
        role="ml_engineer",
        topic="Transformer Architecture",
        difficulty="medium",
        prompt=(
            "Explain self-attention in Transformers. Why do we scale dot products by `sqrt(d_k)`, "
            "and why is multi-head attention preferred over a single attention head?"
        ),
        key_concepts=["Q, K, V matrices", "Softmax weighting", "sqrt(d_k) scaling", "Multi-head subspaces", "O(n^2) complexity"],
        concept_keywords={
            "Q, K, V matrices": ["query", "key", "value", "q", "k", "v"],
            "Softmax weighting": ["softmax", "attention weight", "dot product"],
            "sqrt(d_k) scaling": ["sqrt", "scale", "variance", "vanishing gradient"],
            "Multi-head subspaces": ["multi-head", "head", "subspace", "parallel", "relationship"],
            "O(n^2) complexity": ["o(n^2)", "quadratic", "context length"],
        },
        follow_ups=[
            "How does FlashAttention speed up attention without changing the mathematical output?",
        ],
        hints=[
            "Large dot products push softmax into flat regions with tiny gradients.",
            "Different heads specialize in syntax, coreference, or long-range semantics.",
        ],
        ideal_outline=(
            "Compute `softmax(QK^T / sqrt(d_k))V`. Scaling prevents large dot products from saturating softmax gradients. "
            "Multi-head attention projects Q/K/V into multiple subspaces to capture diverse relationships simultaneously."
        ),
        supports_code=False,
    ),
    Question(
        id="ml-theory-2",
        role="ml_engineer",
        topic="Feature Engineering & Drift",
        difficulty="easy",
        prompt=(
            "After deploying an ML model to production, accuracy drops slowly over 3 months. "
            "Explain data drift vs concept drift and how you would detect and mitigate both."
        ),
        key_concepts=["Data drift vs concept drift", "Distribution monitoring", "Label delay", "Retraining pipeline", "Alerting & rollback"],
        concept_keywords={
            "Data drift vs concept drift": ["data drift", "covariate", "concept drift", "distribution"],
            "Distribution monitoring": ["psi", "ks test", "kl", "histogram", "drift"],
            "Label delay": ["label", "ground truth", "delayed", "proxy"],
            "Retraining pipeline": ["retrain", "fine-tune", "window", "shadow", "canary"],
            "Alerting & rollback": ["alert", "rollback", "monitor", "baseline"],
        },
        follow_ups=[
            "How do you monitor for model degradation when ground-truth labels arrive 30 days later?",
        ],
        hints=[
            "Data drift changes P(X); concept drift changes P(y|X).",
            "Mention PSI, KS test, and canary/shadow evaluation before promoting retrained models.",
        ],
        ideal_outline=(
            "Data drift shifts input feature distributions P(X); concept drift shifts the input-to-label relationship P(y|X). "
            "Monitor features with PSI/KS tests and proxy metrics when labels are delayed, then retrain on recent windows with shadow/canary validation."
        ),
        supports_code=False,
    ),
]


def list_roles() -> list[dict[str, str]]:
    return [{"id": role_id, **meta} for role_id, meta in ROLES.items()]


def get_question_by_id(question_id: str) -> Question | None:
    for q in QUESTIONS:
        if q.id == question_id:
            return q
    return None


def get_questions_for_role(role: str) -> list[Question]:
    role_qs = [q for q in QUESTIONS if q.role == role]
    return role_qs if role_qs else list(QUESTIONS)


# --- Integrated Coding Interview Test Suites (PLAIN BLANK EDITOR — NO AUTO-WRITTEN CODE) ---
_CODING_SUITES: dict[str, dict[str, object]] = {
    "swe-easy-fib": {
        "code_language": "python",
        "entry_point": "fibonacci",
        "starter_code": "",
        "test_cases": [
            {"name": "n = 0", "args": [0], "expected": []},
            {"name": "n = 1", "args": [1], "expected": [0]},
            {"name": "n = 7", "args": [7], "expected": [0, 1, 1, 2, 3, 5, 8]},
            {"name": "n = 10", "args": [10], "expected": [0, 1, 1, 2, 3, 5, 8, 13, 21, 34]},
        ],
    },
    "swe-easy-1": {
        "code_language": "python",
        "entry_point": "two_sum",
        "starter_code": "",
        "test_cases": [
            {"name": "Basic pair", "args": [[2, 7, 11, 15], 9], "expected": [0, 1], "mode": "unordered_pair"},
            {"name": "Duplicate values", "args": [[3, 3], 6], "expected": [0, 1], "mode": "unordered_pair"},
            {"name": "Negative numbers", "args": [[-3, 4, 3, 90], 0], "expected": [0, 2], "mode": "unordered_pair"},
            {"name": "No valid pair", "args": [[1, 2, 3], 10], "expected": [], "mode": "exact"},
        ],
    },
    "swe-easy-2": {
        "code_language": "python",
        "entry_point": "is_valid_brackets",
        "starter_code": "",
        "test_cases": [
            {"name": "Nested valid", "args": ["({[]})"], "expected": True},
            {"name": "Sequential valid", "args": ["()[]{}"], "expected": True},
            {"name": "Wrong order", "args": ["([)]"], "expected": False},
            {"name": "Unclosed opener", "args": ["((("], "expected": False},
            {"name": "Empty string", "args": [""], "expected": True},
        ],
    },
    "swe-hard-1": {
        "code_language": "python",
        "entry_point": "merge_k_sorted_lists",
        "starter_code": "",
        "test_cases": [
            {"name": "Three sorted lists", "args": [[[1, 4, 5], [1, 3, 4], [2, 6]]], "expected": [1, 1, 2, 3, 4, 4, 5, 6]},
            {"name": "Contains empty lists", "args": [[[], [2, 5], [], [-1, 3]]], "expected": [-1, 2, 3, 5]},
            {"name": "All empty", "args": [[[]]], "expected": []},
        ],
    },
    "py-code-1": {
        "code_language": "python",
        "entry_point": "is_palindrome",
        "starter_code": "",
        "test_cases": [
            {"name": "Phrase with punctuation", "args": ["A man, a plan, a canal: Panama"], "expected": True},
            {"name": "Not a palindrome", "args": ["race a car"], "expected": False},
            {"name": "Empty string", "args": [""], "expected": True},
            {"name": "Numeric palindrome", "args": ["12321"], "expected": True},
        ],
    },
    "be-code-1": {
        "code_language": "python",
        "entry_point": "parse_query_params",
        "starter_code": "",
        "test_cases": [
            {"name": "Basic query", "args": ["page=2&sort=asc"], "expected": {"page": "2", "sort": "asc"}},
            {"name": "Leading ? and empty pair", "args": ["?a=1&&b=2"], "expected": {"a": "1", "b": "2"}},
            {"name": "Value with =", "args": ["token=abc=123"], "expected": {"token": "abc=123"}},
            {"name": "Empty string", "args": [""], "expected": {}},
        ],
    },
    "be-code-2": {
        "code_language": "python",
        "entry_point": "count_recent_requests",
        "starter_code": "",
        "test_cases": [
            {"name": "Mixed timestamps", "args": [[1, 5, 8, 10, 12], 10, 5], "expected": 3},
            {"name": "Empty list", "args": [[], 10, 5], "expected": 0},
            {"name": "Exact boundary", "args": [[5, 10], 10, 5], "expected": 2},
        ],
    },
    "py-hard-1": {
        "code_language": "python",
        "entry_point": "retry",
        "starter_code": "",
        "test_cases": [
            {
                "name": "Succeeds on 3rd attempt",
                "mode": "retry_test",
                "args": {"max_attempts": 3, "fail_times": 3, "expect_raise": False},
                "display_input": "max_attempts=3, fails twice then returns 'ok'",
                "expected": ["ok", 3],
            },
            {
                "name": "Raises after max attempts",
                "mode": "retry_test",
                "args": {"max_attempts": 2, "fail_times": 5, "expect_raise": True},
                "display_input": "max_attempts=2, always raises ValueError",
                "expected": 2,
            },
        ],
    },
}

for _q in QUESTIONS:
    _suite = _CODING_SUITES.get(_q.id)
    if _suite:
        _q.code_language = str(_suite["code_language"])
        _q.entry_point = str(_suite["entry_point"])
        _q.starter_code = ""
        _q.test_cases = list(_suite["test_cases"])  # type: ignore[arg-type]

