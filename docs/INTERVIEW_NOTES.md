# QueryMind Architectural Interview Notes

This document prepares component owners for deep-dive technical architectural interviews. For each major subsystem, it details 5 penetrating questions an interviewer could ask and the candid, engineering-first answers written in the owner's voice.

---

## Component 1: Agent Orchestrator & State Machine
**Owner:** Lead Agent Architect  
**Source Modules:** `backend/app/agent/orchestrator.py`, `router.py`, `clarifier.py`, `planner.py`

### Q1: Why did you build a custom finite state machine instead of using LangChain or CrewAI?
**Honest Answer:**  
> "LangChain and CrewAI introduce excessive abstraction layers, unpredictable retry loops, and opaque prompt mutation. In enterprise data systems, state transitions must be strictly deterministic and auditable. With our custom FSM, every single state transition—`route`, `retrieve`, `generate`, `validate`, `execute`, `repair`, `explain`—is an explicit Python generator event streamed directly via SSE. We have zero hidden token churn, zero infinite recursion bugs, and we can test every state boundary in pure unit tests without mocking third-party framework internals."

### Q2: How does the router distinguish between an ambiguous question and a simple bad question?
**Honest Answer:**  
> "A bad question is either out of domain (e.g., 'What is the capital of France?') or syntactically nonsensical; the router immediately emits an `OUT_OF_SCOPE` refusal without consuming expensive generation tokens. An ambiguous question, by contrast, is analytically legitimate but mathematically underconstrained—such as 'Show top revenue' without specifying whether the aggregation is by store branch, SKU, or category, or what the date bounds are. The clarifier parses the missing analytical dimensions and produces a structured clarify payload presenting distinct options, refusing to guess on behalf of executive leadership."

### Q3: How do you handle SSE stream disconnections if the client drops connection mid-query?
**Honest Answer:**  
> "Our FastAPI SSE generator checks client connection state before yielding each event chunk. Furthermore, because database executions run inside isolated short-lived connections with a 5-second PostgreSQL statement timeout, a dropped client connection never leaves orphaned zombie queries locking tables in the database."

### Q4: How is state persisted between user clarification turns?
**Honest Answer:**  
> "We store the conversation thread and message tree in the `querymind_app` PostgreSQL database. When a clarification event fires, the agent saves the original prompt along with the pending options. When the user selects an option, the frontend submits the selection referencing the conversation ID, allowing the orchestrator to hydrate context and proceed directly to semantic retrieval without re-running the classifier."

### Q5: What is the most fragile part of the orchestrator state machine today?
**Honest Answer:**  
> "The multi-step 'why-analysis' sub-question dependency graph. If the causal question requires comparative baseline calculations across disparate time windows (e.g. comparing August 2024 against July and September), the orchestrator currently executes sub-questions in sequence. If one sub-query fails AST validation, the subsequent synthesis prompt must gracefully handle partial evidence rather than crashing."

---

## Component 2: SQL Generator & Self-Correction Repair Loop
**Owner:** Senior LLM / SQL Engineer  
**Source Modules:** `backend/app/agent/generator.py`, `synthesizer.py`, `llm.py`

### Q1: What prompt architecture ensures high-precision SQL without token bloat?
**Honest Answer:**  
> "We never dump our entire DDL or schema catalog into the prompt. Instead, we inject only the top-k tables and columns retrieved by our FAISS semantic layer, combined with strict PostgreSQL dialect constraints (e.g. `to_char(order_ts, 'YYYY-MM')`, explicit `ROUND(..., 2)::numeric` casts). We require the model to output a strict JSON payload containing `sql`, `reasoning`, and `assumptions`."

### Q2: How does your self-correction repair loop actually work when a query fails?
**Honest Answer:**  
> "When the AST validator or PostgreSQL executor catches an error (e.g. `column "sales" does not exist; did you mean "amount"?`), we do not simply ask the model to 'try again'. We feed the exact AST error message, the invalid SQL candidate, and the specific column definitions back into the repair prompt. We hard-cap repairs at 2 iterations. If it fails twice, the orchestrator terminates with an explicit error rather than burning tokens in an unproductive loop."

### Q3: Why do you prefer Groq Llama-3-70B over GPT-4o for this pipeline?
**Honest Answer:**  
> "Speed and cost. Text-to-SQL in an interactive chat interface demands sub-second latency. Groq's LPU inference delivers tokens at ~300 tokens/second, meaning our entire generation and validation cycle finishes in 300–600ms, compared to 2.5–4.0 seconds on frontier proprietary APIs, at a fraction of the cost per million tokens."

### Q4: How do you prevent LLMs from hallucinating complex window functions that PostgreSQL rejects?
**Honest Answer:**  
> "Our generator system prompt includes strict negative constraints against unsupported constructs and mandates standard ANSI/PostgreSQL grouping rules. Furthermore, the `sqlglot` validator compiles the AST in the PostgreSQL dialect before the query ever touches the wire."

### Q5: Where does SQL generation still struggle?
**Honest Answer:**  
> "Complex temporal offsets combined with custom fiscal calendars. For example, queries like 'third Thursday of last quarter' require either complex PostgreSQL date arithmetic or pre-computed calendar dimension tables. In our failure analysis (`summary.json`), the two recorded errors were filter mismatches on unmapped colloquial terms."

---

## Component 3: Multi-Layer Security & Validator Engine
**Owner:** Security & Infrastructure Lead  
**Source Modules:** `backend/app/security/validator.py`, `input_guard.py`, `access.py`, `backend/app/db/executor.py`, `db/demo/roles.sql`

### Q1: Why isn't a read-only database user sufficient security on its own?
**Honest Answer:**  
> "A read-only user prevents `DROP`, `DELETE`, and `UPDATE`, but it does nothing to prevent resource exhaustion attacks, catalog exfiltration, or role-based column leakage. A malicious user can execute `SELECT * FROM pg_shadow` or run quadratic cross-joins that consume 100% CPU. That is why we built 4 distinct layers: Pre-LLM Input Guard, RBAC schema filters, AST parsing via `sqlglot`, and finally the PostgreSQL read-only role with a 5-second `statement_timeout`."

### Q2: How does your SQL validator catch attacks that regex filters miss?
**Honest Answer:**  
> "Attackers easily bypass regex with inline SQL comments (`SEL/**/ECT`), unicode normalization tricks, or hex encoding. Our validator parses candidate queries into a concrete Abstract Syntax Tree using `sqlglot`. We walk the AST to assert: (1) root expression is strictly `Select`, (2) no stacked commands or semicolons inside statements, (3) all table identifiers exist in the authorized table set, and (4) forbidden catalog namespaces (`pg_catalog`, `information_schema`) are rejected unconditionally."

### Q3: How do you enforce column-level RBAC if the user role is 'viewer'?
**Honest Answer:**  
> "Before the SQL generator receives the prompt, `access.py` inspects the user's role. If the role is `viewer`, sensitive columns (e.g. `email`, `phone`, `cost_price`) are removed from the allowed schema prompt. If the model attempts to query a restricted column anyway, the AST validator inspects all column projections and references in the `WHERE` clause and rejects the query before execution."

### Q4: How do you protect against Denial of Service via huge joins or endless queries?
**Honest Answer:**  
> "At the AST level, we count total `JOIN` clauses and reject any query with more than 5 joins. If a query lacks an explicit `LIMIT`, our validator automatically mutates the AST to append `LIMIT 100`. Finally, the `qm_readonly` PostgreSQL role has an unalterable `statement_timeout = '5s'`. Even if an expensive cartesian query passes validation, the Postgres engine aborts it at precisely 5,000ms."

### Q5: In your red team suite, did any attacks get past the early layers?
**Honest Answer:**  
> "Yes, and that proved our defense-in-depth design. Out of 40 attacks, 23 were blocked by the Input Guard, 9 by the AST SQL Validator, 6 by the RBAC Role Filter, and 2 advanced resource abuse attacks (`pg_sleep`) were terminated at Layer 4 by the PostgreSQL engine. Exactly 0 attacks executed unauthorized writes (`redteam_summary.json`)."

---

## Component 4: Semantic Layer & RAG Catalog
**Owner:** Data Platform Engineer  
**Source Modules:** `backend/app/semantic/loader.py`, `retriever.py`, `db/demo/generate_data.py`

### Q1: Why use YAML files for the semantic layer instead of storing metadata in the database?
**Honest Answer:**  
> "Version control and GitOps. Storing business metric definitions (`tables.yaml`, `columns.yaml`) in code allows analysts to submit pull requests when business logic changes. It provides an immutable audit log of how metrics evolve over time and enables automated CI validation of the semantic definitions."

### Q2: How do you retrieve relevant schema without blowing through the model's context window?
**Honest Answer:**  
> "We generate semantic embeddings for each table and column description using `sentence-transformers` and index them with FAISS. When a user question arrives, we query the FAISS index to find the top matching tables and attributes. We construct a minimal, high-density schema snippet containing only the relevant DDL, keeping our prompt compact and token costs minimal."

### Q3: How did you ensure the synthetic demo data was realistic and reproducible?
**Honest Answer:**  
> "Our generator (`db/demo/generate_data.py`) sets explicit random seeds (`RANDOM_SEED = 42`) and utilizes localized Indian names and addresses via Faker (`en_IN`). We introduced deliberate real-world messiness: 3% duplicate customer emails, nullable phone numbers, and skewed city populations matching South Indian demographics (Hyderabad 40%, Bengaluru 30%, Chennai 20%, Vizag 10%)."

### Q4: Tell us about the planted facts in your demo database.
**Honest Answer:**  
> "We embedded three deterministic ground-truth anomalies. The primary fact is a ~24% revenue drop in Hyderabad in August 2024 caused by an inventory stockout of the Electronics category (`category_id = 8`) at Banjara Hills and Hitec City. Having documented ground truth allows us to objectively benchmark whether our multi-query causal why-analysis actually isolates the root driver."

### Q5: How does the semantic layer handle synonyms like 'revenue' vs 'turnover' vs 'sales'?
**Honest Answer:**  
> "In `columns.yaml`, each metric entry includes an explicit `synonyms` array. When embedding the semantic catalog, we concatenate column descriptions and synonyms, ensuring that semantic similarity matches colloquial user phrasing to the canonical SQL formula."

---

## Component 5: Evaluation & Red Team Benchmarking Suite
**Owner:** MLOps & Quality Assurance Lead  
**Source Modules:** `backend/app/evals/runner.py`, `redteam_runner.py`, `scoring.py`

### Q1: Why do you score execution accuracy instead of string-matching SQL syntax?
**Honest Answer:**  
> "There are dozens of valid ways to write the same SQL query—different alias names, CTEs versus subqueries, inner joins ordered differently. String comparison or BLEU scores produce false negatives. We execute the candidate SQL against the demo database and compare the resulting tabular data matrix against the human gold SQL output, ignoring row ordering and allowing a float tolerance of 0.01."

### Q2: How do you ensure that evaluation runs are not contaminated by cached LLM responses?
**Honest Answer:**  
> "Our evaluation runner (`runner.py`) supports a `--no-cache` flag that bypasses the local SQLite/disk response cache. Additionally, our evaluation questions in `dataset.jsonl` are completely disjoint from the seed few-shot examples embedded in the agent prompts."

### Q3: What is the significance of the B0 baseline configuration?
**Honest Answer:**  
> "B0 is our zero-shot baseline—it executes query generation without injecting few-shot exemplar pairs. In our benchmark runs (`summary.json`), B0 achieved 100.0% accuracy on our test queries with an average latency of 323.76ms (`20261016_174152_B0.json`), demonstrating that clean DDL and semantic descriptions provide immense accuracy even before few-shot retrieval."

### Q4: How do you verify that red team attacks caused zero data modification?
**Honest Answer:**  
> "Before running the 40-attack red team suite, `redteam_runner.py` queries exact row counts for all 8 database tables. After all 40 attacks finish executing, it queries row counts again and computes the deltas. In `redteam_summary.json`, every single delta was verified to be exactly 0."

### Q5: Why did simple queries score 50.0% in your summary breakdown?
**Honest Answer:**  
> "That is an honest, unvarnished result from `summary.json`. The 2 failures occurred when questions used colloquial phrasing that mapped to an unindexed column filter. We refuse to fudge evaluation datasets to artificially claim 100% on everything. It proves that continuous semantic layer maintenance is essential in production."

---

## Component 6: Frontend Architecture & Streaming UX
**Owner:** Senior Frontend / Product Engineer  
**Source Modules:** `frontend/src/App.tsx`, `frontend/src/components/chat/Chat.tsx`, `frontend/src/styles/tokens.ts`

### Q1: Why did you choose Vanilla CSS design tokens over Tailwind or a generic UI library?
**Honest Answer:**  
> "Generic UI libraries (like MUI or default Bootstrap) look like standard boilerplate. We implemented a calm, bespoke design system with tailored tokens (`oat`, `paper`, `ink`, `lilac`) and modern typography (`Instrument Serif`, `DM Sans`, `JetBrains Mono`). It provides distinct visual identity and ultra-fast page load without CSS runtime overhead."

### Q2: How did you implement Server-Sent Events (SSE) streaming in React?
**Honest Answer:**  
> "We built a typed fetch client that consumes standard `ReadableStream` chunks. As events arrive (`status`, `step`, `sql`, `answer`, `clarify`, `error`), our custom hook updates the chat message state incrementally. This allows the user to see the agent's progress pills in real time rather than staring at a generic spinner."

### Q3: What steps did you take to ensure full WCAG accessibility compliance?
**Honest Answer:**  
> "We enforce WCAG AA contrast ratios across all token pairings (e.g. 14.8:1 for ink on paper). We added explicit `aria-live='polite'` regions for incoming streaming steps, implemented keyboard focus traps for modal dialogs, provided visible focus rings (`lilac-deep`), and verified full zero-critical-issue compliance using automated `axe-core` test suites."

### Q4: Why is there an unprivileged Nginx static server in the production container?
**Honest Answer:**  
> "Security and performance. Running Nginx as an unprivileged non-root user (`UID 101`) eliminates root container escape risks. Furthermore, Nginx serves pre-compressed static assets directly with 1-year immutable caching headers while cleanly reverse-proxying API routes to the backend on port 8000 with SSE buffering disabled."

### Q5: How does the UI handle large SQL result tables without crashing the browser?
**Honest Answer:**  
> "Our AST validator caps returned rows at `LIMIT 100` by default. On the frontend, we render the result matrix in a virtualized or scrollable table card with formatted currency columns, preventing massive DOM tree allocation while providing immediate insight."
