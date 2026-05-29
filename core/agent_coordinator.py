"""
Agent Coordinator - Routes to existing agents based on mode.

Integrates with:
- Firewall pipeline (input + output checks)
- Cognitive sandbox (belief storage for Mode2/3)
- World mapping engine (cross-world concept translation)

Wraps existing agents in src/ without modification.
"""
import time
from core.config import Mode


class AgentCoordinator:
    """Agent coordinator with sandbox + firewall integration."""

    def __init__(self, engine):
        """
        Args:
            engine: WorldRuntimeEngine instance (has all agents as attributes)
        """
        self._engine = engine
        self._firewall_pipeline = None
        self._sandbox_manager = None
        self._promotion_engine = None
        self._world_registry = None
        self._cross_world_bridge = None
        self._cognition_db = None

    def _ensure_firewall(self):
        """Lazy-load firewall pipeline."""
        if self._firewall_pipeline is None:
            from firewall.pipeline import build_firewall_pipeline
            self._firewall_pipeline = build_firewall_pipeline()

    def _ensure_sandbox(self):
        """Lazy-load sandbox manager with full dependencies."""
        if self._sandbox_manager is None:
            from sandbox.sandbox_manager import SandboxManager
            from databases.lore_db import LoreDB
            self._ensure_cognition()
            # Get db connector from world_manager
            world_mgr = getattr(self._engine, "world_manager", None)
            db_connector = getattr(world_mgr, "db", None) if world_mgr else None
            self._sandbox_manager = SandboxManager(
                cognition_db=self._cognition_db,
                lore_db=LoreDB(db_connector=db_connector),
                orchestrator=getattr(self._engine, "orchestrator", None),
                graph_store=getattr(self._engine, "graph_store", None),
                llm_callback=getattr(self._engine, "_llm_call", None),
            )

    def _ensure_promotion(self):
        """Lazy-load promotion engine."""
        if self._promotion_engine is None:
            from sandbox.promotion_engine import PromotionEngine
            self._promotion_engine = PromotionEngine()

    def _ensure_mapping(self):
        """Lazy-load world mapping system."""
        if self._world_registry is None:
            from mapping.multi_world_registry import MultiWorldRegistry
            from mapping.reality_cultivation_mapper import RealityCultivationMapper
            from mapping.cross_world_bridge import CrossWorldBridge
            from databases.mapping_db import MappingDB

            self._world_registry = MultiWorldRegistry()
            self._mapping_db = MappingDB()

            # Register the reality-cultivation mapper
            rc_mapper = RealityCultivationMapper()
            self._world_registry.register(rc_mapper)

            # Load persisted mappings
            for pair in self._mapping_db.get_world_pairs():
                pass  # Will be populated as mappers are added

            self._cross_world_bridge = CrossWorldBridge(self._world_registry)

    def _ensure_cognition(self):
        """Lazy-load cognition DB."""
        if self._cognition_db is None:
            from databases.cognition_db import CognitionDB
            self._cognition_db = CognitionDB()

    def _get_agent(self, name: str):
        """Get agent by name from engine."""
        agent_map = {
            "roleplay_agent": getattr(self._engine, "roleplay_agent", None),
            "plot_agent": getattr(self._engine, "plot_agent", None),
            "reasoning_agent": getattr(self._engine, "reasoning_agent", None),
            "combat_agent": getattr(self._engine, "combat_agent", None),
            "world_agent": getattr(self._engine, "world_agent", None),
            "cognition_agent": getattr(self._engine, "cognition_agent", None),
            "emotion_agent": getattr(self._engine, "emotion_agent", None),
            "memory_agent": getattr(self._engine, "memory_agent", None),
        }
        return agent_map.get(name)

    def select_agents_for_mode(self, mode: Mode) -> list:
        """Select active agents for a given mode."""
        from core.mode_router import ModeRouter, AgentType
        agent_type = AgentType(mode.value)
        enabled_names = ModeRouter.get_enabled_agents(agent_type)
        agents = []
        for name in enabled_names:
            agent = self._get_agent(name)
            if agent is not None:
                agents.append((name, agent))
        return agents

    def execute_pipeline(self, mode: Mode, user_id: str, question: str,
                         context: dict) -> dict:
        """
        Execute mode-specific pipeline with firewall + sandbox integration.

        Returns:
            dict with answer, firewall_results, sandbox_stored, agents_invoked, depth_used
        """
        from core.mode_router import ModeRouter, AgentType
        from core.config import MODE_BEHAVIOR

        self._ensure_firewall()

        # Convert Mode enum to AgentType enum (they share same numeric values)
        agent_type = AgentType(mode.value)

        pipeline = ModeRouter.get_pipeline(agent_type)
        firewall_layer_count = ModeRouter.get_firewall_layer_count(agent_type)
        uses_sandbox = ModeRouter.uses_sandbox(agent_type)

        intent = context.get("intent", "general")
        entities = context.get("entities", [])
        complexity = context.get("complexity", "simple")
        memory_context = context.get("memory_context", "")

        firewall_results = []
        sandbox_stored = []
        agents_invoked = []
        depth_used = 1

        # Phase 1: Input firewall (all modes that have firewall_layers > 0)
        if firewall_layer_count > 0:
            fw_context = {
                "user_message": question,
                "mode": mode.value,
                "user_relationship": context.get("user_relationship", "neutral"),
                "recent_questions": context.get("recent_questions", []),
            }
            firewall_results = self._firewall_pipeline.check_input(question, fw_context, firewall_layer_count)

            # If input is blocked, return firewall rejection
            if self._firewall_pipeline.is_blocked(firewall_results):
                blocking = self._firewall_pipeline.get_blocking_results(firewall_results)
                violation_text = "; ".join(
                    f"{r.layer}: {', '.join(r.violations)}" for r in blocking
                )
                return {
                    "answer": f"（眉头微蹙）此言有误。",
                    "firewall_results": [r.__dict__ for r in firewall_results],
                    "sandbox_stored": [],
                    "agents_invoked": [],
                    "depth_used": 0,
                }

        # Phase 2: Execute mode-specific pipeline
        answer = self._execute_mode_logic(mode, user_id, question, context)
        agents_invoked = MODE_BEHAVIOR[mode.value]["enabled_agents"]
        depth_used = MODE_BEHAVIOR[mode.value]["max_depth"]

        # Phase 3: Output firewall (for Mode2/3)
        output_firewall_layers = 0
        if mode.value >= 2:
            output_firewall_layers = firewall_layer_count

        if output_firewall_layers > 0:
            out_fw_context = {
                "user_message": question,
                "mode": mode.value,
                "user_relationship": context.get("user_relationship", "neutral"),
                "llm_callback": getattr(self._engine, "_llm_call", None),
            }
            out_results = self._firewall_pipeline.check_output(answer, out_fw_context, output_firewall_layers)
            firewall_results.extend(out_results)

            # If output is blocked, modify answer
            if self._firewall_pipeline.is_blocked(out_results):
                answer = f"（目光微凝）此言恐有偏颇。"

        # Phase 4: Sandbox storage (for Mode2/3) - run in background to not block response
        if uses_sandbox:
            self._ensure_sandbox()
            self._ensure_promotion()
            import threading, traceback
            def _run_pipeline():
                try:
                    print(f"[Sandbox] Starting background pipeline...")
                    result = self._store_beliefs_from_response(
                        mode, user_id, question, answer, context
                    )
                    print(f"[Sandbox] Pipeline complete: {result}")
                except Exception as e:
                    print(f"[Sandbox] Pipeline error: {e}")
                    traceback.print_exc()
            threading.Thread(target=_run_pipeline, daemon=True).start()
            sandbox_stored = ["processing_background"]

        return {
            "answer": answer,
            "firewall_results": [r.__dict__ for r in firewall_results],
            "sandbox_stored": sandbox_stored,
            "agents_invoked": agents_invoked,
            "depth_used": depth_used,
        }

    def _execute_mode_logic(self, mode, user_id, question, context):
        """Execute mode-specific agent logic to generate raw answer."""
        intent = context.get("intent", "general")
        entities = context.get("entities", [])
        memory_context = context.get("memory_context", "")

        # Mode0: direct roleplay
        if mode == Mode.MODE0:
            roleplay = self._get_agent("roleplay_agent")
            if roleplay:
                return roleplay.generate_response(
                    user_id, intent, question, memory_context=memory_context
                )

        # Mode2: reality → cultivation mapping via cognition agent
        if mode == Mode.MODE2:
            self._ensure_mapping()
            cog_agent = self._get_agent("cognition_agent")
            parsed = context.get("reality_parse")

            # If not already parsed, try reality parsing
            if not parsed and self._engine.reality_parser:
                parsed = self._engine.reality_parser.parse(question)

            if parsed and parsed.get("is_reality_question"):
                # Use world mapping to translate concepts
                translated, mapped = self._cross_world_bridge.translate_query(
                    question, "现实", "仙逆"
                )
                context["translated_query"] = translated
                context["mapped_concepts"] = mapped

                if cog_agent:
                    result = cog_agent.process(
                        user_id, question, parsed, memory_context=memory_context
                    )
                    return result.get("answer", "")

            # Fallback to mode1 dispatch
            return self._dispatch_mode1(user_id, question, intent, entities, memory_context)

        # Mode3: full cognitive cycle
        if mode == Mode.MODE3:
            self._ensure_cognition()
            if self._engine.cognitive_engine:
                result = self._engine.cognitive_engine.query(question, context={
                    "user_id": user_id,
                    "entities": entities,
                    "complexity": context.get("complexity", "simple"),
                })
                if result and result.get("answer"):
                    return result["answer"]
            # Fallback
            return self._dispatch_mode1(user_id, question, intent, entities, memory_context)

        # Mode1: existing dispatch logic
        return self._dispatch_mode1(user_id, question, intent, entities, memory_context)

    def _store_beliefs_from_response(self, mode, user_id, question, answer, context):
        """
        Run full cognitive pipeline on Mode2/3 conversation.

        Builds conversation text from question + answer, then calls
        SandboxManager.process_conversation() which handles:
        extract → dedup → store → verify → promote/reject
        """
        stored_ids = []

        # Build conversation transcript for belief extraction
        conversation = f"用户: {question}\n\n王林: {answer}"
        session_id = f"{user_id}_{int(time.time())}"

        self._ensure_sandbox()
        self._ensure_cognition()

        result = self._sandbox_manager.process_conversation(
            conversation=conversation,
            session_id=session_id,
        )

        stored_ids = result.get("stored", [])
        promoted_ids = result.get("promoted", [])
        rejected_ids = result.get("rejected", [])

        if promoted_ids:
            print(f"[AgentCoordinator] Promoted {len(promoted_ids)} beliefs to long-term cognition")
        if rejected_ids:
            print(f"[AgentCoordinator] Rejected {len(rejected_ids)} sandbox beliefs")

        return stored_ids

    def _dispatch_mode1(self, user_id, question, intent, entities, memory_context):
        """Mode1 dispatch using existing engine routing."""
        engine = self._engine

        # Relationship query with graph
        if intent == "relationship" and engine.graph_store:
            if len(entities) >= 2:
                rel = engine.graph_store.get_relationship(entities[0], entities[1])
                if rel:
                    if rel.get("direct"):
                        rel_text = f"{rel['source']}与{rel['target']}的关系：{rel['relation']}（羁绊度 {rel.get('weight', 0)}/10）"
                    else:
                        path_str = " → ".join(rel.get("path", []))
                        rel_text = f"{rel['source']}与{rel['target']}通过 {rel.get('hops', 0)} 层关系相连：{path_str}"
                    return rel_text
            elif len(entities) == 1:
                neighbors = engine.graph_store.get_neighbors(entities[0], depth=2)
                if neighbors:
                    lines = [f"【{entities[0]}的关系网络】"]
                    for n in neighbors[:10]:
                        lines.append(f"  → {n.get('name', '')}：{n.get('relation', '')}")
                    return "\n".join(lines)

        # Combat analysis
        if intent == "combat" and len(entities) >= 2 and engine.combat_agent:
            result = engine.combat_agent.analyze(entities[0], entities[1], memory_context)
            return result.get("answer", "")

        # Complex reasoning
        if engine.reasoning_agent and engine.reasoning_agent.is_complex(question):
            result = engine.reasoning_agent.process(question, memory_context)
            return result.get("answer", "")

        # Plot analysis
        if intent in ("story", "plot") and engine.plot_agent:
            result = engine.plot_agent.analyze_plot(question, memory_context)
            return result.get("answer", "")

        # Fallback to roleplay
        roleplay = self._get_agent("roleplay_agent")
        if roleplay:
            return roleplay.generate_response(
                user_id, intent, question,
                npc_name=entities[0] if entities else None,
                character_name=entities[0] if entities else None,
                memory_context=memory_context
            )
        return f"（平淡开口）{question}"
