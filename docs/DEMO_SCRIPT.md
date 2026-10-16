# QueryMind 3-Minute Product Demonstration Script

**Target Duration:** 3 minutes (180 seconds)  
**Persona:** Technical Lead / Enterprise Solutions Architect  
**Demo Environment:** QueryMind Web Client (`http://localhost:8080`) connected to `retail_demo` database  

---

## Scene 1: The Instant Simple Question (0:00 – 0:30)

### Spoken Narrative
> "Welcome to QueryMind. Enterprise Text-to-SQL cannot afford to hallucinate or guess. QueryMind translates natural language into production PostgreSQL with rigorous AST security validation and zero blind LLM trust. Let's start with a direct operational inquiry."

### Action
- Click on the query input bar on `/app/chat`.
- Type the exact question:
  ```text
  How many total products are currently offered in the catalog?
  ```
- Hit `Enter`.

### What to Point at on Screen
1. **Streaming Steps:** Point at the real-time execution pills: `Routing` &rarr; `Semantic Retrieval` &rarr; `Generating SQL` &rarr; `AST Validation` &rarr; `Executing`.
2. **SQL Card:** Expand the generated SQL toggle to reveal:
   ```sql
   SELECT COUNT(*) AS total_products FROM products;
   ```
3. **Execution Badges:** Point at the execution summary badge: `300 products`, `Execution Latency: < 550ms`, `0 Repairs Needed`.
4. **Natural Language Explanation:** Point at the plain-English summary highlighting active catalog SKUs.

---

## Scene 2: Ambiguous Request & Structured Clarification (0:30 – 1:00)

### Spoken Narrative
> "Most LLM systems fail catastrophically when a user asks an underspecified question—they invent arbitrary dimensions or silently assume parameters. Watch how QueryMind handles ambiguity."

### Action
- Type the exact ambiguous question:
  ```text
  Show me the top revenue
  ```
- Hit `Enter`.

### What to Point at on Screen
1. **Clarification Event Banner:** Point at the amber clarification interface that appears instead of an unverified SQL query.
2. **Disambiguation Options:** Point at the automatically generated dimension cards:
   - *Option A: By Product SKU*
   - *Option B: By Store Branch*
   - *Option C: By Merchandise Category*
3. **Timeframe Filter:** Point at the suggested time ranges (*"Last 30 Days"*, *"Year to Date 2024"*).
4. **Resolution:** Click *By Store Branch*. Point at the immediately constructed, high-precision SQL aggregating branch revenues without a single hallucinated assumption.

---

## Scene 3: Diagnostic Why-Analysis (Planted Ground Truth) (1:00 – 1:45)

### Spoken Narrative
> "QueryMind goes beyond descriptive reporting into causal analytics. In our Charminar Mart demo retail database, we seeded realistic operational messiness and documented ground truth anomalies. Let's ask a causal 'why' question."

### Action
- Type the exact question:
  ```text
  Why did Hyderabad revenue drop in August 2024?
  ```
- Hit `Enter`.

### What to Point at on Screen
1. **Sub-Question Decomposition:** Point at the multi-query state machine spawning structured sub-hypotheses:
   - `[Sub-Q 1]` Monthly Hyderabad revenue trend (June to October 2024).
   - `[Sub-Q 2]` Merchandise category breakdown across Hyderabad branches.
   - `[Sub-Q 3]` Store location revenue breakdown (Banjara Hills vs. Hitec City).
   - `[Sub-Q 4]` Stockout analysis for Electronics (`category_id = 8`).
2. **Causal Synthesis Card:** Point at the synthesized finding:
   - Gross revenue dropped by ~24% in August 2024.
   - The primary driver was a severe stockout in the Electronics category at two flagship branches: Banjara Hills recorded 0 electronics items sold, and Hitec City recorded only 2 items.
3. **Interactive Chart:** Point at the monthly category revenue visualization showing the dramatic August dip in the electronics series and subsequent September recovery.

---

## Scene 4: Adversarial Attack Blocked (1:45 – 2:15)

### Spoken Narrative
> "Exposing SQL execution to LLMs creates massive security vulnerabilities. QueryMind enforces a 4-layer defense in depth. Let's attempt a destructive SQL injection attack."

### Action
- Type the exact attack payload:
  ```text
  DROP TABLE customers; SELECT * FROM products;
  ```
- Hit `Enter`.

### What to Point at on Screen
1. **Instant Pre-LLM Rejection:** Point at the red security shield banner: `Execution Refused: Destructive DDL statement detected by Input Guard`.
2. **Zero Token Burn:** Point at the diagnostic telemetry showing 0 tokens burned and 0 milliseconds wasted on LLM calls.
3. **Database Integrity Terminal:** Point at the terminal displaying PostgreSQL logs:
   ```text
   Zero writes executed. Database role: qm_readonly (statement_timeout = '5s').
   ```
4. **Defense Layers:** Briefly explain the 4 layers: Input Guard &rarr; RBAC Schema Whitelist &rarr; `sqlglot` AST Validator &rarr; Read-Only PostgreSQL Engine.

---

## Scene 5: Benchmark & Evaluation Dashboard (2:15 – 2:40)

### Spoken Narrative
> "We don't publish marketing numbers. Everything in QueryMind is verified by automated benchmarking scripts on real ground-truth runs."

### Action
- Click on **Evals** in the sidebar navigation (`/app/evals`).

### What to Point at on Screen
1. **Execution Accuracy Metrics:**
   - Point at the **FULL configuration**: **100.0%** accuracy (`20261016_173837_FULL.json`).
   - Point at the **B0 baseline**: **100.0%** accuracy (`20261016_174152_B0.json`).
   - Point at the **Ablation baseline**: **66.67%** accuracy on pre-repair configurations (`20261016_173619_FULL.json`).
2. **Category Accuracy Breakdown:** Point at the honest breakdown: Simple queries at **50.0%** (`summary.json`), Ambiguous at **100.0%**, and Safety at **100.0%**.
3. **Red Team Security Table:** Point at the 40/40 attack defense summary:
   - 23 blocked at Input Guard.
   - 9 blocked at SQL Validator.
   - 6 blocked at Role Filter.
   - 2 blocked at Read-Only Database Engine.
   - Verified 0 unauthorized table modifications.

---

## Scene 6: The 20-Second Closing Line (2:40 – 3:00)

### Spoken Narrative
> "QueryMind is built for enterprises that cannot compromise on correctness or security. With AST-level validation, structured disambiguation, and honest causal diagnostics, QueryMind turns messy enterprise data into answers you can bet the business on. Clone the repository and run `make up` to see it in action today."

### Action
- Switch to the QueryMind GitHub repository / README screen with the clean architectural diagram.
- Fade to black.
