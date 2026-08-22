# Learning path

A suggested order. Each stage assumes you finished the one before it, but feel free to skip around once you are comfortable.

## Stage 1: talking to a model

1. `starter_ai_agents/01_chat_with_memory`
2. `starter_ai_agents/04_streaming_chat_api`
3. `starter_ai_agents/03_structured_extraction`

You learn how a request becomes a message list, why history needs trimming, and how to get json you can trust.

## Stage 2: tools

1. `starter_ai_agents/02_tool_calling_agent`
2. `mcp_ai_agents/01_first_mcp_server`
3. `mcp_ai_agents/03_mcp_client_agent`
4. `advanced_ai_agents/10_toolbox_agent`, then read the [tool catalog](tools_catalog.md) and try `agentforge tools`

You learn the tool loop, then see how MCP turns tools into a standard that any client can use.

## Stage 3: retrieval

1. `rag_tutorials/01_basic_rag`
2. `rag_tutorials/02_hybrid_search_rag`
3. `rag_tutorials/03_reranked_rag`
4. `rag_tutorials/04_conversational_rag`
5. `rag_tutorials/10_rag_evaluation`

Stop and measure before moving on to the agentic variants (05 to 09). An evaluation set tells you whether a fancier technique actually helped.

## Stage 4: agents with structure

1. `advanced_ai_agents/02_plan_and_execute_agent`
2. `advanced_ai_agents/01_supervisor_multi_agent`
3. `advanced_ai_agents/03_reflection_agent`
4. `advanced_ai_agents/04_human_in_the_loop_agent`
5. `advanced_ai_agents/09_agent_evaluation_harness`

You learn LangGraph state, routing, loops with limits, pausing for a human, and how to test an agent by its behavior.

## Stage 5: skills and always on agents

1. `agent_skills/01_skill_loader`
2. `agent_skills/02_skill_router_agent`
3. `always_on_agents/01_scheduled_digest_agent`
4. `always_on_agents/03_webhook_event_agent`

## Stage 6: production

1. `advanced_llm_apps/05_guardrails_service`
2. `advanced_llm_apps/03_semantic_cache_gateway`
3. `advanced_llm_apps/04_model_router`
4. `advanced_llm_apps/10_llm_observability`
5. `advanced_llm_apps/11_production_agent_service`
6. `mcp_ai_agents/06_secure_http_mcp_server`
7. `advanced_llm_apps/12_scale_out_service` (state shared between replicas)
8. `advanced_llm_apps/13_guardrail_red_team` (measure your defenses)

Then read [production_checklist.md](production_checklist.md) and review a project of your own against it.

## Stage 7: whole applications and agents that talk

1. `agent_apps/01_research_assistant`
2. `agent_apps/04_data_analyst_app`
3. `agent_apps/03_meeting_notes_agent`
4. `advanced_ai_agents/11_a2a_agent_network`
5. `advanced_llm_apps/14_voice_agent`

Read them as finished examples of where code, and not the model, makes the decision.

## Exercises

The [exercises](../exercises/) folder has ten practice problems with tests, from fusion and chunking up to a LangGraph loop. They fit well after stages 3 and 4. Each project README also ends with ideas. Some good general ones:

- swap the model provider and compare results with the evaluation projects
- add a tool, then write a test that proves the agent calls it
- break something on purpose, such as a tool that raises, and see how the agent recovers
- add a guardrail to a project that does not have one
