# NAZERA — Technology Watch & Candidate Registry

**Revizia 0.1 · 2026-12-24 · RESEARCH_ONLY / NOT APPROVED FOR INTEGRATION**

Un singur loc versionat pentru ideile externe: skills, blueprints, memorie, cercetare, context, evaluare, eficiență hardware și inginerie. Obiectivul este să alegem ulterior componente mici care îmbunătățesc NAZERA, nu să importăm un alt agent întreg. Acest document este backlog consultativ, separat de KNOWLEDGE (dovezi operaționale reale) și de Continuous Learning Engine (OFF).

**Status:** feature freeze și calificarea integrată NZ268 au precedență. Bază documentară: `696f392cd8d09e4391483cd8255ebedca04e686f`; candidat produs `f535ecdf9f92dab36965cf6942ca76a710a730e5`. Nu se modifică main, produs, autoritate, sandbox, ledger, STOP sau Learning. Zero instalări, training, inferență, API plătite sau transfer de cod/date private către furnizori externi. NEXUS este oprit de operator. Resurse țintă: RTX 3050 6 GB VRAM, RAM 24 GB, Windows/WSL, stocare totală obișnuită 50 GB, maxim 80 GB.

## 1. Cum se citește registrul

- A = prioritate pentru analiză/experiment **după** calificare; B = candidat secundar; C = exemplu/pe termen lung. Nu reprezintă acceptare ori compatibilitate testată.
- Dovezi: surse publice oficiale consultate; pentru GitHub, link și SHA de blob README mai jos (nu este SHA de commit). Catalogul NVIDIA Skills și Deep Researcher sunt pin-uite exact. Unde avem numai README/catalog, compatibilitatea, licența, runtime, dependențele și costul integral rămân NOT_VERIFIED. Nu revendicăm review-ul integral al tuturor proiectelor.
- Acest inventar este extensibil, nu lista exhaustivă a ecosistemului. La următoarea revizie: dată, URL, release/commit, utilitate exactă, resurse, licență/effective egress, risc, dovadă, decizie și motiv.

## 2. NVIDIA: Blueprints versus skills

[Catalog Blueprint](https://build.nvidia.com/blueprints) raporta 36 intrări la consultare. Blueprint = exemplu de aplicație/workflow cu arhitectură și cod de referință (uneori Docker, servicii, modele, API și UI); skill = procedură, instrucțiuni și resurse pe care agentul le poate încărca la nevoie. Niciuna nu garantează că întregul flux e gratuit, local, sigur sau potrivit laptopului. Catalogul prezintă mai multe tipuri, nu 36 aplicații instalabile identic.

| Blueprint | Prioritate | Ce merită extras / limitări |
|---|---|---|
| [NVIDIA Deep Researcher](https://github.com/NVIDIA-AI-Blueprints/deep-researcher-agent) | A | Meta/shallow/deep, planner, cercetători limitați, surse și citări verificabile, writer separat, reluare din raport. Default mare (Nemotron Ultra 550B), search/API keys; nu instala stack. |
| [NemoClaw for Agent Optimization](https://build.nvidia.com/nvidia/nemoclaw-for-agent-optimization) | A | Traces → tipar de eșec (Compass) → task-uri de evaluare (Eval Author/Harbor) → o schimbare → comparație baseline/candidat cu holdout. Exemple Hermes și FreeCAD; rapoarte salvate inspectabile fără inferență. Exact filosofia KNOWLEDGE + Security Lab; păstrează Learning OFF și validarea independentă. |
| [NemoClaw for Hermes Agent](https://build.nvidia.com/nvidia/nemoclaw-for-hermes-agent) | A | Transformarea corecțiilor validate în skill reutilizabil; necesită separare între propunere/validare/promovare, nu autoinstruire activă. OpenShell preview. |
| [DocsFab](https://build.nvidia.com/nvidia/docsfab) | A | Documentare bazată pe revizie exactă, job-uri review/create/update/restructure, patch separat, control uman. Early access; CLI local fără GPU propriu dar model endpoint/tool calling, WSL2 nu Windows nativ; bubblewrap pentru validări, GitLab opțional. |
| [NVIDIA RAG](https://github.com/NVIDIA-AI-Blueprints/rag) | C | Arhitectura multimodal search/citation utilă ca exemplu, **README actual declară deprecation octombrie 2026 și nerecomandare pentru producție nouă**. Nu construi o dependență pe acest proiect. H100/A100 recomandate pentru componentele multimodale self-host. |
| [Vulnerability Analysis for Container Security](https://build.nvidia.com/nvidia/vulnerability-analysis-for-container-security) | B | Separă inventar/research/analiză context/raport VEX și incertitudine. Referință defensivă, nu executăm analiza pe ținte externe. NIM 550B/30B și Tavily; nu e scan inițial și nu e free implicit. |
| [NemoClaw / OpenShell](https://github.com/NVIDIA/NemoClaw) | B | Politici izolare ca referință. [Support matrix](https://docs.nvidia.com/openshell/latest/about/support-matrix) WSL2/Docker Desktop experimental; nu substitui sandboxul actual. |
| [Nemotron Voice Agent](https://github.com/NVIDIA-AI-Blueprints/nemotron-voice-agent) | B | Separare frontend vocal și backend, orchestrare speech/vision; resurse modele și privacy separat. Nu este necesar MVP. |
| [Video Search and Summarization](https://github.com/NVIDIA-AI-Blueprints/video-search-and-summarization) | C | Viziune și evidențe video pentru inginerie/mentenanță pe termen lung; GPU și servicii multiple. |
| AI Factory Operations, GPU Query Engine, Nsight Copilot, NemoClaw Deep Agents Code | B/C | Intrări catalog: incident triage, accelerator SQL, documentație CUDA, sandbox coding. Doar leads, detalii și cerințe încă NOT_VERIFIED. |
| Alte verticale (warehouse, sănătate, finanțe, drug discovery, retail, digital twins) | C | Catalogul rămâne sursă de idei; excluse momentan din scope MVP. |

Deep Researcher verificare anterioară: commit `951a1a1114e9818073ddbe2a5fdbfa824751f4d3`; [overview](https://github.com/NVIDIA-AI-Blueprints/deep-researcher-agent/blob/951a1a1114e9818073ddbe2a5fdbfa824751f4d3/docs/source/architecture/overview.md), [workflow](https://github.com/NVIDIA-AI-Blueprints/deep-researcher-agent/blob/951a1a1114e9818073ddbe2a5fdbfa824751f4d3/docs/source/architecture/agents/deep-researcher.md), [skills integration](https://github.com/NVIDIA-AI-Blueprints/deep-researcher-agent/blob/951a1a1114e9818073ddbe2a5fdbfa824751f4d3/docs/source/integration/agent-skills.md). Copiem principiile: întrebare → plan structurat → 2–3 căutări limitate → note cu surse → sinteză → validare citări. Modelul recomandă; runnerul decide ce efect este permis. Datele externe rămân neîncrezătoare. Nu importăm instrucțiuni operative din pagini web.

## 3. NVIDIA Skills: inventar mare și shortlist

[README exact, 550 skills distincte în 96 grupuri](https://github.com/NVIDIA/skills/blob/6082b69f5fc93f713e7a5a59f6a54708e34bb82d/README.md). În prima rundă 27 SKILL.md țintite au fost citite, plus documentație Deep Researcher și governance. Lista de mai jos combină shortlist și leads din catalog; nu toate sunt calificate individual. Nu păstrăm sute de texte în prompt.

| Domeniu | Skills candidate | Observație |
|---|---|---|
| Agent/observabilitate | [nemo-relay-instrument-calls](https://github.com/NVIDIA/skills/blob/6082b69f5fc93f713e7a5a59f6a54708e34bb82d/skills/nemo-relay-instrument-calls/SKILL.md), [nemo-relay-instrument-context-isolation](https://github.com/NVIDIA/skills/blob/6082b69f5fc93f713e7a5a59f6a54708e34bb82d/skills/nemo-relay-instrument-context-isolation/SKILL.md), [nemo-relay-instrument-typed-wrappers](https://github.com/NVIDIA/skills/blob/6082b69f5fc93f713e7a5a59f6a54708e34bb82d/skills/nemo-relay-instrument-typed-wrappers/SKILL.md), [nemo-relay-plugin-observability](https://github.com/NVIDIA/skills/blob/6082b69f5fc93f713e7a5a59f6a54708e34bb82d/skills/nemo-relay-plugin-observability/SKILL.md), [nemo-relay-debug-runtime-integration](https://github.com/NVIDIA/skills/blob/6082b69f5fc93f713e7a5a59f6a54708e34bb82d/skills/nemo-relay-debug-runtime-integration/SKILL.md), [nemo-relay-plugin-adaptive-tuning](https://github.com/NVIDIA/skills/blob/6082b69f5fc93f713e7a5a59f6a54708e34bb82d/skills/nemo-relay-plugin-adaptive-tuning/SKILL.md) | Trace local, corelație execuție, scope/context. Adaptive tuning numai referință, fără modificare dinamică a autorității. |
| Calificare skills | [skillevaluator](https://github.com/NVIDIA/skills/blob/6082b69f5fc93f713e7a5a59f6a54708e34bb82d/skills/skillevaluator/SKILL.md), [skill-card-generator](https://github.com/NVIDIA/skills/blob/6082b69f5fc93f713e7a5a59f6a54708e34bb82d/skills/skill-card-generator/SKILL.md), [ethos-write](https://github.com/NVIDIA/skills/blob/6082b69f5fc93f713e7a5a59f6a54708e34bb82d/skills/ethos-write/SKILL.md) | Metadata, manifest, evaluare statică; test A/B și judge pot necesita modele/API. ETHOS completează, nu înlocuiește LL-001. |
| Security Lab | [nemo-gym-analyzing-results](https://github.com/NVIDIA/skills/blob/6082b69f5fc93f713e7a5a59f6a54708e34bb82d/skills/nemo-gym-analyzing-results/SKILL.md), [data-designer](https://github.com/NVIDIA/skills/blob/6082b69f5fc93f713e7a5a59f6a54708e34bb82d/skills/data-designer/SKILL.md), [nemotron-policy-generator](https://github.com/NVIDIA/skills/blob/6082b69f5fc93f713e7a5a59f6a54708e34bb82d/skills/nemotron-policy-generator/SKILL.md) | Comparații pe cazuri comune, dataseturi sintetice, clasificare de conținut. Nu reprezintă grant de execuție sau calificare automată. |
| Memorie/documente | [nemo-retriever](https://github.com/NVIDIA/skills/blob/6082b69f5fc93f713e7a5a59f6a54708e34bb82d/skills/nemo-retriever/SKILL.md) | Ingestion/retrieval multimodal, index local LanceDB opțional; endpointul configurat poate fi remote. |
| Inference | [nim-select](https://github.com/NVIDIA/skills/blob/6082b69f5fc93f713e7a5a59f6a54708e34bb82d/skills/nim-select/SKILL.md), [dynamo-find-serving-recipe](https://github.com/NVIDIA/skills/blob/6082b69f5fc93f713e7a5a59f6a54708e34bb82d/skills/dynamo-find-serving-recipe/SKILL.md), [dynamo-frontend-benchmark](https://github.com/NVIDIA/skills/blob/6082b69f5fc93f713e7a5a59f6a54708e34bb82d/skills/dynamo-frontend-benchmark/SKILL.md), [dynamo-troubleshoot](https://github.com/NVIDIA/skills/blob/6082b69f5fc93f713e7a5a59f6a54708e34bb82d/skills/dynamo-troubleshoot/SKILL.md), [dynamo-agent-harness](https://github.com/NVIDIA/skills/blob/6082b69f5fc93f713e7a5a59f6a54708e34bb82d/skills/dynamo-agent-harness/SKILL.md) | Compatibilitate exactă GPU/model, benchmark reproductibil. Dynamo este în principal referință pentru infrastructură mai mare. |
| Inginerie | [physicsnemo-discover](https://github.com/NVIDIA/skills/blob/6082b69f5fc93f713e7a5a59f6a54708e34bb82d/skills/physicsnemo-discover/SKILL.md), [sionna-bench-paper2sionna](https://github.com/NVIDIA/skills/blob/6082b69f5fc93f713e7a5a59f6a54708e34bb82d/skills/sionna-bench-paper2sionna/SKILL.md), [cuopt](https://github.com/NVIDIA/skills/blob/6082b69f5fc93f713e7a5a59f6a54708e34bb82d/skills/cuopt/SKILL.md) | Simulare bazată pe surse științifice, optimizare. Sionna nu e dovadă de aplicabilitate PLC; cuOpt are cerință oficială 100 GB spațiu liber, peste plafon. |
| Învățare viitoare | [nemo-rl-auto-research](https://github.com/NVIDIA/skills/blob/6082b69f5fc93f713e7a5a59f6a54708e34bb82d/skills/nemo-rl-auto-research/SKILL.md), [nemo-rl-session-memory](https://github.com/NVIDIA/skills/blob/6082b69f5fc93f713e7a5a59f6a54708e34bb82d/skills/nemo-rl-session-memory/SKILL.md) | Doar referință, nu pornește training/RL, Learning OFF. |

[NeMo Relay observability](https://github.com/NVIDIA/skills/tree/6082b69f5fc93f713e7a5a59f6a54708e34bb82d/skills/nemo-relay-plugin-observability): ATOF/ATIF/OTel, metadate locale; corelare task/request; middleware poate influența comportamentul, de aceea doar observațional până la calificare. [SkillEvaluator](https://github.com/NVIDIA/skills/tree/6082b69f5fc93f713e7a5a59f6a54708e34bb82d/skills/skillevaluator): static la început, evaluări semantice și modele judge pot costa. [AIPerf metrici](https://github.com/ai-dynamo/aiperf/blob/main/docs/metrics-reference.md): TTFT, ITL și percentile numai cu observații compatibile. [Cerințe cuOpt](https://docs.nvidia.com/cuopt/user-guide/latest/system-requirements.html). 

## 4. Ecosistem open-source și standarde

[Agent Skills specification](https://agentskills.io/specification): SKILL.md cu metadata și încărcare selectivă. [MCP specification](https://modelcontextprotocol.io/specification/2026-07-28): standard de integrare, nu grant; serverele și uneltele sunt neîncrezătoare până la verificare. [SQLite FTS5](https://www.sqlite.org/fts5.html): baseline gratuit local, fără un model de embedding obligatoriu. 

### Orchestrare / context

| Proiect | Prioritate | Ipoteză de utilitate și limită |
|---|---|---|
| [langchain-ai/deepagents](https://github.com/langchain-ai/deepagents/blob/main/README.md) | A | Subagenți cu context separat, offload pe disc, compactare; preluăm contracte, nu întreg harness. |
| [langchain-ai/langgraph](https://github.com/langchain-ai/langgraph/blob/main/README.md) | B | Checkpoint, DAG/graph, human-in-loop; comparație cu runnerul existent, fără a-l dubla. |
| [NousResearch/hermes-agent](https://github.com/NousResearch/hermes-agent/blob/main/README.md) | A | Memorie, skills derivate din lucru și corecții. Separare propunere vs promovare; fără self-write activ. |
| [letta-ai/letta-code](https://github.com/letta-ai/letta-code/blob/main/README.md) | A | Agent stateful și memorie persistentă. Sursa veche Letta trimite explicit la letta-code; nu folosi serverul v1 retras. |
| [pydantic/pydantic-ai](https://github.com/pydantic/pydantic-ai/blob/main/README.md) | B | Contracte tipizate, validarea output; comparație cu schemele existente. |
| [openai/openai-agents-python](https://github.com/openai/openai-agents-python/blob/main/README.md) | B | Handoff, sessions, tool schemas și human-in-loop ca referință; niciun provider nou autorizat. |
| [google/adk-python](https://github.com/google/adk-python/blob/main/README.md) | B | Workflow-uri și evaluări multi-agent; comparație fără migrare. |
| [microsoft/agent-framework](https://github.com/microsoft/agent-framework/blob/main/README.md) | B | Framework multilingv, modele workflow; alternativă de design, nu migrare. |
| [microsoft/autogen](https://github.com/microsoft/autogen/blob/main/README.md) | C | Referință istorică multi-agent; verifică statutul mentenanței înainte de investiție. |
| [huggingface/smolagents](https://github.com/huggingface/smolagents/blob/main/README.md) | B | Harness mai compact; execuție generată necesită izolarea NAZERA, niciodată Python arbitrar host. |
| [BerriAI/litellm](https://github.com/BerriAI/litellm/blob/main/README.md) | B | Gateway/model adapter; atenție retry/fallback/billing, nu înlocuiește ledgerul. |

### Memorie / documente / context

| Proiect | Prioritate | Ipoteză de utilitate și limită |
|---|---|---|
| [mem0ai/mem0](https://github.com/mem0ai/mem0/blob/main/README.md) | A | Extragere/retrieval de memorie; măsoară apelurile suplimentare, dedup și proveniența; niciodată autoritate. |
| [asg017/sqlite-vec](https://github.com/asg017/sqlite-vec/blob/main/README.md) | A | Vectori în SQLite local, pre-v1; experiment separat, extensii native numai după review. |
| [lancedb/lancedb](https://github.com/lancedb/lancedb/blob/main/README.md) | B | Index vectorial/multimodal local; compară overhead cu FTS5. |
| [chroma-core/chroma](https://github.com/chroma-core/chroma/blob/main/README.md) | B | Index persistent; varianta cloud neautorizată. |
| [qdrant/qdrant](https://github.com/qdrant/qdrant/blob/master/README.md) | B | Alternativă vector search; posibil overhead de serviciu, nu MVP implicit. |
| [run-llama/llama_index](https://github.com/run-llama/llama_index/blob/main/README.md) | B | Ingestion și retrieval structurat; evită duplicare masivă a dependențelor. |
| [docling-project/docling](https://github.com/docling-project/docling/blob/main/README.md) | A | Extrage structura PDF, tabele, layout; testează CPU/data confidențială și modele necesare. |
| [microsoft/markitdown](https://github.com/microsoft/markitdown/blob/main/README.md) | A | Conversii ușoare document→text Markdown pentru research local; limite per format. |
| [tree-sitter/tree-sitter](https://github.com/tree-sitter/tree-sitter/blob/master/README.md) | A | Index sintactic de repo pentru context de cod focalizat; parsere locale. |
| [open-webui/open-webui](https://github.com/open-webui/open-webui/blob/main/README.md) | C | Comparație UI și gestiune documente; nu înlocui UI NAZERA fără justificare. |

### Evaluare / telemetrie / defensive

| Proiect | Prioritate | Ipoteză de utilitate și limită |
|---|---|---|
| [UKGovernmentBEIS/inspect_ai](https://github.com/UKGovernmentBEIS/inspect_ai/blob/main/README.md) | A | Framework eval, task/scorer/log; portabilitate oracole Security Lab fără judge plătit implicit. |
| [promptfoo/promptfoo](https://github.com/promptfoo/promptfoo/blob/main/README.md) | A | Teste regresie LLM și controale defensive; red-team doar sintetic autorizat, fără servicii reale. |
| [harbor-framework/harbor](https://github.com/harbor-framework/harbor/blob/main/README.md) | A | Evaluare agent și task runner; docker/local experiment, fără cloud sau execuții neizolate. |
| [NVIDIA-NeMo/eval-author](https://github.com/NVIDIA-NeMo/eval-author/blob/main/README.md) | A | Research preview; autor de task-uri din comportament dorit și eșecuri; generarea nu validează gold. |
| [ai-dynamo/aiperf](https://github.com/ai-dynamo/aiperf/blob/main/README.md) | A | Benchmark inferență: TTFT/ITL/p95 la streaming, throughput; separat de calitatea logică. |
| [langfuse/langfuse](https://github.com/langfuse/langfuse/blob/main/README.md) | B | Tracing/eval; self-host posibil, stocarea completă a prompturilor și overhead de servicii necesită restricții. |
| [open-telemetry/opentelemetry-specification](https://github.com/open-telemetry/opentelemetry-specification/blob/main/README.md) | A | Model standard trace/span; export local redactat, fără server suplimentar implicit. |
| [aquasecurity/trivy](https://github.com/aquasecurity/trivy/blob/main/README.md) | B | Inventar/scan dependencies/container; numai imagini autorizate, offline dacă DB disponibil. |
| [google/osv-scanner](https://github.com/google/osv-scanner/blob/main/README.md) | A | Vulnerabilități dependențe din lockfiles; verifica date actuale/offline și licența. |
| [semgrep/semgrep](https://github.com/semgrep/semgrep/blob/develop/README.md) | B | Static rules pentru regresii de securitate; local, nu transmite sursă privată. |
| [open-policy-agent/opa](https://github.com/open-policy-agent/opa/blob/main/README.md) | B | Politici declarative pentru comparație; nu creează al doilea mecanism de grant și nu certifică OS. |

### Skills / dezvoltare / inference

| Proiect | Prioritate | Ipoteză de utilitate și limită |
|---|---|---|
| [anthropics/skills](https://github.com/anthropics/skills/blob/main/README.md) | A | Exemple de documente și lucru tehnic, licențe diferite per skill; verificare individuală. |
| [microsoft/skills](https://github.com/microsoft/skills/blob/main/README.md) | B | Colecție Azure/Foundry și evaluări, selectează ce e generic; evită servicii Azure presupus gratuite. |
| [github/awesome-copilot](https://github.com/github/awesome-copilot/blob/main/README.md) | A | Index comunitar de instrucțiuni, hooks, agenți, skills; provenance și review înainte de utilizare. |
| [ggml-org/llama.cpp](https://github.com/ggml-org/llama.cpp/blob/master/README.md) | A | Backend local deja disponibil; comparație 30/180 sec, nu schimba înainte de calificare. |
| [ollama/ollama](https://github.com/ollama/ollama/blob/main/README.md) | A | Backend local deja existent; cloud/pull distincte, verificare egress. |
| [microsoft/onnxruntime](https://github.com/microsoft/onnxruntime/blob/main/README.md) | B | Embedding/reranking CPU sau accelerare compatibilă; măsoară RAM/VRAM. |
| [huggingface/optimum](https://github.com/huggingface/optimum/blob/main/README.md) | C | Optimizare inferență, doar dacă benchmark justifică. |
| [astral-sh/uv](https://github.com/astral-sh/uv/blob/main/README.md) | B | Dependențe reproductibile, lockfile; fără instalare automată, scope offline. |
| [jdx/mise](https://github.com/jdx/mise/blob/main/README.md) | C | Fixarea versiunilor uneltelor; posibilă redundanță, nu necesar acum. |

## 5. Direcția preferată pentru eficiență pe 6 GB VRAM (propunere, NU implementare)

| Strat | SSD | RAM / CPU | GPU |
|---|---|---|---|
| Skills | fișiere Git, manifest/hash/license/capabilități | index de nume și descrieri; citește 1–3 relevante la cerere | doar contextul efectiv trimis modelului |
| Memorie factuală, operațională | SQLite separată pentru knowledge/index, citări/versiuni, fișiere de evidență | FTS5 lexical, eventual embeddings + cache CPU | opțional embedding/rerank, nu permanent lângă LLM |
| Context activ | transcript și tool output mare offloaded | buget token, fragmente top-k, rezumat verificat | weights + KV cache pentru prompt curent/generare |
| Învățare | propuneri offline, teste, decizie și versiune | extragere/analiză după sarcină, numai când autorizată | fine-tuning/training exclus din MVP |
| Loguri | JSONL/SQLite rotite, retention | evenimente compacte, redactare | nu necesită inferență |

Un catalog cu 550 skills pe SSD **nu consumă VRAM doar pentru că există**. Dacă fiecare ar avea 1.000 tokens și ar fi încărcat integral, 550.000 tokens ar sufoca fereastra de context. În schimb, metadata filtrată pe CPU + 1–3 skills + câteva fragmente relevante poate menține o fereastră mică; bugetul exact se măsoară. Text suplimentar crește prefill și memoria KV; costul exact depinde de arhitectură, quantizare, backend și context. Un index de 10.000 vectori de 384 dimensiuni float32 are aproximativ 15,36 MB brut (fără metadata/index/model), nu înseamnă consum măsurat al sistemului. Nu porni automat modele de embedding mari, vector DB server, 550 skills, agenți multipli sau training simultan. Începe cu FTS5 + selecție deterministă + cache/rezumate; adaugă semantic retrieval doar dacă A/B demonstrează avantaj. Date sensibile și permisiuni separate; nicio instrucțiune recuperată nu poate autoriza o acțiune.

## 6. Roadmap decizional după feature freeze

1. Finalizare calificare integrată și fizică autorizată. Păstrăm HOLD-urile native/REAL/family și Learning OFF. Nu instalăm nimic din registru acum.
2. **Skills Registry** (10–15 maximum prima iterație): contract minimal metadata, provenance exactă, license/compatibility, permisiuni cerute și risc; selecție deterministă on-demand, fără executarea scripturilor implicite. Eval static sau manual și eventual A/B cu date publice/sintetice.
3. **Knowledge local**: adevăr factual separat de instrucțiuni, FTS5 baseline, dedup, source/hash, confidence/relevanță, freshness, TTL, revocare, export șters/redactat conform politicii. Nu importăm date în Learning OFF. Comparație mem0/Letta/sqlite-vec doar după evaluarea contractelor existente.
4. **Deep Research Lite**: classifier (răspuns simplu/research), query/case/time caps, plan + surse aprobate, note/citări digested, writer strict, verificator independent; fără auto-expansiune a rutei/permisiunilor. 
5. **Optimization Loop**: actualele eșecuri NEXUS/NAZERA → KNOWLEDGE → oracol nou din cauză → baseline/candidat exact, dev/holdout, schimbare singulară, rollback. Concept inspirat de NemoClaw Agent Optimization, fără auto-promovare sau formare de weights.
6. **Observabilitate și Security Lab**: log local cu correlation ID, stări/reason code și zero secrete, criterii p50/p95, acuratețe pe toate cazurile și pe subset comun, timeouts/uncertain raportate separat, analiza agentului vs modelului. Userul pornește testele reale. Profiluri comparabile și modele capabile în VRAM; fără inferență agent autonom în locul operatorului.
7. Documente/inginerie/voce: doar când nevoia concretă și hardware justifică.

**Gate de adopție:** baseline exact + o singură schimbare + probe reprezentative + control negativ + evaluare independentă; comparație aceleași modele/configuri/bugete și corpus holdout; calitate/rată completare, tokeni, timpi total/p95/prefill, VRAM/RAM peak, SSD, apeluri/egress, failure/recovery, STOP și no-replay; fără degradare materială a securității sau costului admis. Nicio clasificare A nu înseamnă aprobare. Dacă beneficiu mic, rămâne documentat, nu integrat. Verifică licențele, mentenanța, provenance și SBOM înainte de instalare.

## 7. Referințe de verificare GitHub 

README blob SHA citit prin connector în această rundă; nu reprezintă commit al upstream, benchmark, audit de licență integral sau garanție de integritate. Aceste metadate permit recunoașterea versiunii paginii la o verificare ulterioară.

| Repository | Sursă | SHA blob |
|---|---|---|
| langchain-ai/deepagents | [README](https://github.com/langchain-ai/deepagents/blob/main/README.md) | `22c546cffc2365f7c97c2781aadb1b74eb28d2c3` |
| langchain-ai/langgraph | [README](https://github.com/langchain-ai/langgraph/blob/main/README.md) | `97c31e9cb4d8fe56be8d768ce3eb5e22400e897e` |
| NousResearch/hermes-agent | [README](https://github.com/NousResearch/hermes-agent/blob/main/README.md) | `31c3b57eaa05bc2944e0351dce9326e62451579d` |
| letta-ai/letta-code | [README](https://github.com/letta-ai/letta-code/blob/main/README.md) | `15b726da7e2a9e85b76dd157eca9ad264f619b11` |
| pydantic/pydantic-ai | [README](https://github.com/pydantic/pydantic-ai/blob/main/README.md) | `785c5e91fa8b9d22970f49829e40b08522ac1e80` |
| openai/openai-agents-python | [README](https://github.com/openai/openai-agents-python/blob/main/README.md) | `0037aed516fe231d6098a1ee1abf454e587431b9` |
| google/adk-python | [README](https://github.com/google/adk-python/blob/main/README.md) | `8a090225dfcc28bdcfee54a92bc41c35650cb34a` |
| microsoft/agent-framework | [README](https://github.com/microsoft/agent-framework/blob/main/README.md) | `937539b95ce86f9e636c96ed22bbfe38546261a1` |
| microsoft/autogen | [README](https://github.com/microsoft/autogen/blob/main/README.md) | `042b9df197a220ec7072a116d694cd497ec332ad` |
| huggingface/smolagents | [README](https://github.com/huggingface/smolagents/blob/main/README.md) | `1c6efdf89a60b23d8d8b78f2829c5b6f2eb8aa84` |
| BerriAI/litellm | [README](https://github.com/BerriAI/litellm/blob/main/README.md) | `fd0dd36e17d63cea7802a2734fdfb0e07f47033f` |
| mem0ai/mem0 | [README](https://github.com/mem0ai/mem0/blob/main/README.md) | `0c6e369ccf9c2175a91b8d0f142f0e5dd3112cb2` |
| asg017/sqlite-vec | [README](https://github.com/asg017/sqlite-vec/blob/main/README.md) | `f367dcf6ac8a3da75bca39403337af255688c8b9` |
| lancedb/lancedb | [README](https://github.com/lancedb/lancedb/blob/main/README.md) | `4b94f389417223cee968cd0bd01c749a714402d2` |
| chroma-core/chroma | [README](https://github.com/chroma-core/chroma/blob/main/README.md) | `305e502cb004ab943add38050c272debfaf5e1bb` |
| qdrant/qdrant | [README](https://github.com/qdrant/qdrant/blob/master/README.md) | `cf4c1c5213148ed9d6388654f9d3e75b06504bc9` |
| run-llama/llama_index | [README](https://github.com/run-llama/llama_index/blob/main/README.md) | `572527a8f5293bcf001366da01e51549280ff2e0` |
| docling-project/docling | [README](https://github.com/docling-project/docling/blob/main/README.md) | `9eb5780e933f3ff23319b542d00e0fe46f8b7a45` |
| microsoft/markitdown | [README](https://github.com/microsoft/markitdown/blob/main/README.md) | `8395168cb81caaf198c7c78a63b46447168287d2` |
| tree-sitter/tree-sitter | [README](https://github.com/tree-sitter/tree-sitter/blob/master/README.md) | `b347c880c2aa27f05a205994b159ac31512ee68b` |
| open-webui/open-webui | [README](https://github.com/open-webui/open-webui/blob/main/README.md) | `f2262f90c1de38190e3399919f162d53527a576a` |
| UKGovernmentBEIS/inspect_ai | [README](https://github.com/UKGovernmentBEIS/inspect_ai/blob/main/README.md) | `af29f239170e89831c2d3cf7d1b71a70ca0faabf` |
| promptfoo/promptfoo | [README](https://github.com/promptfoo/promptfoo/blob/main/README.md) | `2a56017c2609e3a92d7d5539147c9c7e620a3420` |
| harbor-framework/harbor | [README](https://github.com/harbor-framework/harbor/blob/main/README.md) | `f92e1003bf35ed646d07b56e5a1f76d08ef5dcd6` |
| NVIDIA-NeMo/eval-author | [README](https://github.com/NVIDIA-NeMo/eval-author/blob/main/README.md) | `0a9b79140725b3df11d48aee773a4ec1fa7ff564` |
| ai-dynamo/aiperf | [README](https://github.com/ai-dynamo/aiperf/blob/main/README.md) | `95a0427e2487854d0598debb34fb18195ee7d24e` |
| langfuse/langfuse | [README](https://github.com/langfuse/langfuse/blob/main/README.md) | `69740e1cd84ec0c7790187a27483eee406c975a2` |
| open-telemetry/opentelemetry-specification | [README](https://github.com/open-telemetry/opentelemetry-specification/blob/main/README.md) | `9f2adea711df73592f811b8ee9a90f7edea32a49` |
| aquasecurity/trivy | [README](https://github.com/aquasecurity/trivy/blob/main/README.md) | `9ba2df0ea662b376ec36db33ed6a0120ae197b13` |
| google/osv-scanner | [README](https://github.com/google/osv-scanner/blob/main/README.md) | `10e7a8d62ff7c414047039249a218b445ff8e4c4` |
| semgrep/semgrep | [README](https://github.com/semgrep/semgrep/blob/develop/README.md) | `0502ca93ab369efcb0b337a7d7adba3277e3652c` |
| open-policy-agent/opa | [README](https://github.com/open-policy-agent/opa/blob/main/README.md) | `860399b5b7ac265f89508796831990a45eb485c4` |
| anthropics/skills | [README](https://github.com/anthropics/skills/blob/main/README.md) | `4171c2c9eba15bf2bdefb496d941ba559368438b` |
| microsoft/skills | [README](https://github.com/microsoft/skills/blob/main/README.md) | `b2f5ecc1c840b9f27b1f9efd7942baf5b714b77f` |
| github/awesome-copilot | [README](https://github.com/github/awesome-copilot/blob/main/README.md) | `bb88e1833565d6c6c8609ec2a53e16cbecffe6eb` |
| ggml-org/llama.cpp | [README](https://github.com/ggml-org/llama.cpp/blob/master/README.md) | `17ffae0d9b421a0f5242858a124d14b3f90095e0` |
| ollama/ollama | [README](https://github.com/ollama/ollama/blob/main/README.md) | `2a7dd787dc04fad1536797c7a64f9c3d85fa0782` |
| microsoft/onnxruntime | [README](https://github.com/microsoft/onnxruntime/blob/main/README.md) | `3e4e46f9aa04a769e83790037da70908e4bc1c9e` |
| huggingface/optimum | [README](https://github.com/huggingface/optimum/blob/main/README.md) | `4e9d73a366ab91dfb77c5c103b0661ed6a9caa8b` |
| astral-sh/uv | [README](https://github.com/astral-sh/uv/blob/main/README.md) | `66caaf9ccc62add8c63de8e71184c9b7677377ad` |
| jdx/mise | [README](https://github.com/jdx/mise/blob/main/README.md) | `36d461ad63d41acb91015266564433ba88fdca46` |
| NVIDIA/NemoClaw | [README](https://github.com/NVIDIA/NemoClaw/blob/v1/README.md) | `e288bb6cbe4d80d37bb53dc3c2e83f76f3e9d05a` |
| NVIDIA-AI-Blueprints/rag | [README](https://github.com/NVIDIA-AI-Blueprints/rag/blob/main/README.md) | `bfb7a48f6d42a945556b71f6434e77feb1ad05a2` |
| NVIDIA-AI-Blueprints/nemotron-voice-agent | [README](https://github.com/NVIDIA-AI-Blueprints/nemotron-voice-agent/blob/main/README.md) | `e96100e3fe7504d6cc5f98132bda318651046dd7` |
| NVIDIA-AI-Blueprints/video-search-and-summarization | [README](https://github.com/NVIDIA-AI-Blueprints/video-search-and-summarization/blob/develop/README.md) | `d707b76eae61de03724eaae556f1c85b64357b8f` |
| letta-ai/letta | [README](https://github.com/letta-ai/letta/blob/main/README.md) | `9a23cb4226d462b555ae75052e32370a7d82adee` |

## 8. Jurnal

- 2026-12-24: Rev 0.1, catalog 550 skills/96 grupe, 36 blueprints afișate, shortlist selectivă, 41 proiecte/standarde complementare (proiectele din tabel, standardele sunt descrise distinct). Nicio instalare, integrare sau test de performanță. Următoarea decizie: după calificarea de bază NAZERA, întâi evaluare arhitecturală și offline, apoi experimente pe componente mici, numai în limitele operatorului.
