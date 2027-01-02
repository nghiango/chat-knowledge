"""Frozen v1.29 English study bank. Each row has two evidence markers and two rubric facts.
D definition, E explanation, C comparison, T troubleshooting, K code, M multi-document.
The final four entries per topic are held out. Never import this module in production.
"""
BANK = {
"Java": """D;jmm;happens-before;What does the Java Memory Model define?;Rules for shared memory between threads;Visibility or ordering constraints
E;volatile;atomic;Why is incrementing a volatile Java counter unsafe?;Volatile provides visibility;Increment is a compound operation and can lose updates
D;pecs;super;What is PECS in Java generics?;Producer extends;Consumer super
K;extends;super;Which Java wildcard bounds let me copy from a source list to a destination list?;Source uses ? extends T;Destination uses ? super T
C;arraylist;linkedlist;How do ArrayList and LinkedList differ in indexed access?;ArrayList uses constant time indexing;LinkedList traverses nodes in linear time
T;hashmap;mutable;Why can a mutable HashMap key become impossible to find?;Mutation changes hash or equality;Lookup can search the wrong bucket or miss the entry
E;string;immutable;Why can Java safely share pooled strings?;Strings are immutable;Sharing references cannot change the contents
D;garbage;reachab;How does Java decide which objects are eligible for garbage collection?;Reachability from GC roots matters;Unreachable objects can be reclaimed
K;optional;orelseget;When should I use Optional.orElseGet instead of orElse?;orElse evaluates its argument eagerly;orElseGet supplies a value lazily when empty
C;runnable;callable;How do Runnable and Callable differ in Java?;Callable can return a result while Runnable is void;Callable allows checked exceptions
E;parallel;forkjoin;What resource do Java parallel streams share by default?;ForkJoinPool common pool;Other concurrent work can share its workers
T;deadlock;order;How can I avoid Java deadlocks when taking several locks?;Use a consistent lock acquisition order;Avoid circular waiting
K;stream;filter;What does filter do in a Java Stream pipeline?;Keeps elements matching a predicate;Intermediate or lazy operation
D;classloader;delegation;What is parent delegation in Java class loading?;Asks the parent loader first;Local loading follows if parent cannot load
C;stack;heap;How do JVM stack and heap storage differ?;Stacks hold per-thread execution frames;Heap contains shared objects
T;concurrentmodificationexception;iterator;How can I remove Java list entries during iteration safely?;Direct structural modification risks fail-fast exception;Use iterator removal or removeIf
D;record;immutable;Are Java records deeply immutable?;Record components are final;Referenced mutable objects can still change
K;completablefuture;thencompose;When should I use thenCompose with CompletableFuture?;Continuation returns another stage;Flattens the nested result
C;reentrantlock;synchronized;How does lock release differ for synchronized and ReentrantLock?;Monitor releases automatically on exit;Explicit unlock normally in finally
E;boxing;integer;Why can comparing boxed Java integers with == be misleading?;Reference equality rather than value equality;Caching can make some identical values share a reference""",
"Spring": """D;inversion of control;container;What is inversion of control in Spring?;Container manages objects;Application delegates creation or wiring
E;constructor;injection;Why prefer constructor injection in Spring?;Required dependencies explicit;Supports final fields or easy testing
C;component;bean;How do @Component and @Bean register Spring beans differently?;Component scanning finds annotated classes;Bean marks a factory method
K;primary;bean;What does @Primary do in Spring dependency injection?;Multiple matching beans;Prefers one candidate for single injection
T;circular;constructor;Why can a circular dependency break Spring constructor injection?;Beans require each other;Neither can be constructed first
D;singleton;container;What does Spring singleton scope mean?;One instance per bean definition;Scoped to the container
E;proxy;advice;How does Spring AOP apply advice?;Proxy intercepts method calls;Advice runs around a matching execution
K;postconstruct;inject;When is @PostConstruct called in Spring?;After dependencies are injected;During initialization before normal use
C;requires_new;required;How do REQUIRED and REQUIRES_NEW differ in Spring transactions?;Required joins an existing transaction;Requires new starts independent transaction
T;rollback;unexpectedrollbackexception;Why can a Spring transaction throw UnexpectedRollbackException?;Transaction marked rollback-only;Outer commit cannot succeed
D;dispatcherServlet;controller;What role does DispatcherServlet play in Spring MVC?;Front controller receives requests;Dispatches to appropriate handler
K;requestbody;json;How does Spring bind a JSON request with @RequestBody?;Reads request body;Message converter deserializes to Java object
C;restcontroller;responsebody;How does @RestController differ from @Controller?;RestController includes response body semantics;Controller can resolve views
T;lazyinitializationexception;session;Why does Hibernate throw LazyInitializationException?;Lazy association accessed;Session or persistence context already closed
E;n+1;fetch;Why use a fetch join for the JPA N+1 problem?;Repeated queries fetch associations per row;Join fetch loads related data in one query
K;version;optimistic;How does JPA @Version detect concurrent changes?;Version checked on update;Stale version causes optimistic locking failure
D;actuator;health;What is Spring Boot Actuator used for?;Operational monitoring endpoints;Health or metrics example
C;filter;interceptor;How do servlet filters and Spring MVC interceptors differ?;Filter works at servlet layer;Interceptor runs around MVC handler
E;profile;configuration;How do Spring profiles support different environments?;Activate selected profiles;Conditional configuration or bean registration
T;csrf;token;Why might Spring Security reject a POST with CSRF enabled?;Unsafe request needs CSRF token;Missing or invalid token leads to rejection""",
"Kafka": """D;producer;topic;What is a Kafka producer?;Client that writes records;Sends them to a topic
D;partition;offset;What is a Kafka offset?;Position of a record;Scoped to a partition
C;topic;partition;How do a Kafka topic and partition differ?;Topic is a logical stream;Partition is an ordered subdivision
E;replica;leader;How does Kafka replication improve availability?;Followers copy leader data;Eligible replica can take over
K;acks;isr;What does acks=all require in Kafka?;Leader waits for acknowledgments;All current in-sync replicas
T;min.insync.replicas;acks;Why can Kafka reject a write with acks=all?;Too few in-sync replicas;Count below configured minimum
D;lag;offset;What is Kafka consumer lag?;End offset compared with consumer position;Indicates backlog
E;rebalance;partition;What happens when a new consumer joins a Kafka group?;Group assignment changes or rebalances;Partitions distributed among members
K;auto.offset.reset;earliest;When does Kafka auto.offset.reset=earliest apply?;No valid committed offset;Start at earliest available record
C;compaction;retention;How does Kafka log compaction differ from time-based retention?;Compaction keeps latest value per key;Time retention deletes old segments
D;tombstone;null;What is a Kafka tombstone?;Keyed record with null value;Signals deletion in compacted topic
T;max.poll.interval.ms;rebalance;Why might a slow Kafka consumer lose its partitions?;Exceeded interval between polls;Group rebalances
E;idempoten;sequence;How does Kafka idempotent production handle retries?;Producer identity and sequence numbers;Broker suppresses duplicates
K;linger.ms;batch;What does increasing Kafka linger.ms do?;Waits longer for more records;Larger batches may increase latency
C;at-most-once;at-least-once;Compare at-most-once and at-least-once Kafka delivery.;At most once permits loss;At least once permits duplicates
E;schema;compatib;Why check Kafka schema compatibility?;Producer and consumer schemas evolve;Protect readers from incompatible changes
D;controller;kraft;What role does KRaft play in Kafka?;Manages cluster metadata;Replaces ZooKeeper
K;read_committed;transaction;What does read_committed hide from Kafka consumers?;Aborted transactional data excluded;Committed transactional records visible
T;hot partition;key;Why can a skewed Kafka key distribution cause a hot partition?;Frequent keys concentrate messages;Uneven processing load
C;pull;consumer;Does Kafka push messages to consumers or do they pull them?;Consumers fetch or poll;Consumers control consumption pace""",
"Redis": """D;redis;cache;What are common Redis use cases?;Caching;Another practical application such as sessions or rate limiting
K;expire;ttl;How do I give a Redis key a lifetime in seconds?;EXPIRE with key and seconds or SET EX;Key removed after expiry
C;set;sorted set;How does a Redis sorted set differ from a set?;Set stores unique unordered members;Sorted set orders members by score
D;hash;field;What is a Redis hash?;One key contains multiple fields;Fields map to values
E;pipeline;round trip;Why does Redis pipelining improve throughput?;Send several commands without waiting individually;Reduces network round trips
T;cache stampede;lock;How can a lock limit a Redis cache stampede?;Concurrent misses trigger duplicate work;Only lock holder rebuilds cache
K;incr;atomic;What does INCR do in Redis?;Atomic increment by one;Missing key starts at zero
C;pub/sub;streams;How do Redis Streams differ from Pub/Sub for offline consumers?;Pub/Sub can lose messages while offline;Streams retain entries for later reading
D;sentinel;failover;What is Redis Sentinel?;Monitors Redis instances;Coordinates automatic failover
E;cluster;slot;How does Redis Cluster partition keys?;Hashes keys to slots;Slots assigned across nodes
T;crossslot;hash tag;How can I avoid CROSSSLOT errors in Redis Cluster?;Multi-key operations need same slot;Use shared hash tag
K;multi;exec;What do MULTI and EXEC do in Redis?;MULTI queues commands;EXEC executes them without interleaving
E;watch;exec;How does Redis WATCH provide optimistic locking?;Monitors keys for change;EXEC aborts if watched key changed
C;lru;lfu;How do Redis LRU and LFU eviction differ?;LRU uses recency;LFU uses frequency
T;maxmemory;noeviction;What happens when Redis reaches maxmemory under noeviction?;Existing keys are not evicted;Memory-growing writes can fail
D;bitmap;bit;What is a Redis bitmap?;Bit operations on strings;Individual bits represent flags
K;zadd;score;How does ZADD update a Redis sorted set?;Adds a member with score;Existing member score can change
E;hyperloglog;cardinality;Why use Redis HyperLogLog for unique visitors?;Approximate distinct count;Low bounded memory
T;big key;latency;Why can a big Redis key cause latency spikes?;Large operation takes time;Other clients can be blocked
C;list;stream;How do Redis lists and streams differ for message replay?;Popping removes list items;Stream entries can be read again""",
"Database": """D;acid;durability;What does ACID mean for database transactions?;Atomicity and consistency;Isolation and durability
E;index;write;Why do indexes slow down database writes?;Additional data structures;Must maintain them during changes
C;primary key;foreign key;How do primary and foreign keys differ?;Primary uniquely identifies a row;Foreign key references another key
K;group by;having;How do I filter SQL groups after aggregation?;Group by forms groups;Having filters aggregated groups
T;deadlock;transaction;What causes a database deadlock?;Transactions hold resources;Cycle of waits
D;dirty read;uncommitted;What is a dirty read?;Read another transaction's changes;Before commit
E;mvcc;version;How does MVCC reduce database read contention?;Multiple versions of rows;Readers use snapshots without blocking writers
C;inner join;left join;How does SQL LEFT JOIN differ from INNER JOIN?;Inner requires matching rows;Left preserves unmatched left rows
K;explain;plan;How do I inspect the execution plan of a SQL query?;Use EXPLAIN;Shows scan or join choices
T;lost update;lock;How can locking prevent lost database updates?;Concurrent updates can overwrite changes;Locking serializes access or detects conflict
D;normalization;redundan;What is database normalization?;Organize data into related tables;Reduce redundancy
E;composite;prefix;Why does column order matter in a composite database index?;Ordered by leading columns;Leftmost prefix helps lookups
C;sharding;replication;How do database sharding and replication differ?;Sharding splits data;Replication copies data
K;count;null;How does SQL COUNT(column) treat NULL compared with COUNT(*)?;Column count ignores nulls;Star counts rows
T;replication lag;stale;Why might a read replica return stale data?;Replication is delayed;Recent writes may not yet be visible
D;phantom;transaction;What is a phantom read?;Repeat a predicate query;Matching row set changes due to another transaction
E;wal;crash;How does write-ahead logging support crash recovery?;Log persisted before data pages;Recovery replays logged changes
C;optimistic;pessimistic;How do optimistic and pessimistic database locking differ?;Optimistic checks conflicts later;Pessimistic acquires locks first
K;savepoint;rollback;What is a SQL transaction savepoint used for?;Marks an intermediate point;Partial rollback within transaction
T;offset;pagination;Why can deep OFFSET pagination be slow?;Database skips many earlier rows;Work grows with offset""",
"Across topics": """M;volatile;transaction;Compare Java volatile visibility with database transaction isolation.;Volatile provides thread visibility;Isolation controls concurrent transaction visibility
M;garbage collection;eviction;Compare JVM garbage collection and Redis eviction.;Garbage collection reclaims unreachable objects;Redis evicts keys under memory pressure
M;hashmap;redis;How does a Java HashMap differ from Redis as a cache?;HashMap lives in local process;Redis can be shared across processes
M;kafka;pub/sub;Compare Kafka and Redis Pub/Sub when a subscriber disconnects.;Kafka retains records for replay;Redis Pub/Sub misses offline messages
M;synchronized;redis;Why use a Redis lock instead of Java synchronized across services?;Java monitor limited to one JVM;Redis coordinates different processes
M;spring;consumer group;Compare a Spring singleton and a Kafka consumer group.;Singleton instance scoped to container;Group shares partition processing
M;dead-letter;rollback;Compare Kafka dead-letter handling with database rollback.;Dead-letter isolates failed messages;Rollback undoes transaction changes
M;threadlocal;session;Compare Java ThreadLocal and Redis session storage.;ThreadLocal is per thread;Redis session state can be shared across servers"""
}

KINDS = dict(D="definition", E="explanation", T="troubleshooting", C="comparison", K="code", M="multi-document")


def cases():
    for topic, block in BANK.items():
        lines = block.splitlines()
        for i, line in enumerate(lines, 1):
            kind, a, b, question, first, second = line.split(";")
            yield dict(id=f"{topic[:3]}-{i:02}", topic=topic, kind=KINDS[kind], question=question,
                       split="holdout" if i > len(lines)-4 else "development",
                       markers=(a.lower(), b.lower()), facts=(first, second))
