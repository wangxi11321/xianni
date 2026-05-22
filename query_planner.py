# ========== 认知查询引擎模块 ==========
# Cognitive Query Engine - 认知查询引擎
#
# 核心架构：
# 用户问题 → IntentAnalyzer → QueryPlanner → ToolRouter → Multi-Source Query
#                                                                        ↓
#                                            EvidenceChain ← Reasoning Engine
#                                                                        ↓
#                                                              Persona Output
#
# 不是简单的 NL2SQL，而是"认知因果查询"

import json


class IntentAnalyzer:
    """
    意图识别器

    职责：
    1. 理解问题本质
    2. 判断查询类型
    3. 识别实体
    """

    # 问题类型分类
    QUERY_TYPES = {
        "fact_lookup": "单实体事实查询",
        "relationship_query": "关系查询",
        "timeline_query": "时间线查询",
        "emotion_analysis": "情感分析",
        "causal_reasoning": "因果推理",
        "multi_hop_reasoning": "多跳推理",
        "character_analysis": "角色分析",
        "combat_analysis": "战斗分析",
        "worldbuilding_query": "世界观查询"
    }

    # 复杂度等级
    COMPLEXITY_LEVELS = {
        "simple": {
            "description": "单实体问题",
            "max_steps": 1,
            "required_sources": ["sql"]
        },
        "moderate": {
            "description": "多实体问题",
            "max_steps": 2,
            "required_sources": ["sql", "graph"]
        },
        "complex": {
            "description": "多跳推理问题",
            "max_steps": 4,
            "required_sources": ["sql", "graph", "vector"]
        },
        "causal": {
            "description": "因果推理问题",
            "max_steps": 6,
            "required_sources": ["sql", "graph", "vector", "timeline"]
        }
    }

    # 关键词到维度的映射
    DIMENSION_KEYWORDS = {
        "timeline": ["历程", "发展", "过程", "经过", "时间线", "何时", "什么时候", "先后", "顺序"],
        "relationship": ["关系", "恩怨", "仇恨", "情感", "爱", "恨", "师徒", "兄弟", "父子", "仇人"],
        "emotion": ["心情", "情绪", "感受", "性格", "态度", "冷漠", "孤独", "快乐", "悲伤", "愤怒"],
        "combat": ["战斗", "对决", "战争", "杀戮", "灭", "打败", "战胜"],
        "realm": ["境界", "修为", "突破", "等级", "元婴", "化神", "踏天"],
        "artifact": ["法宝", "神器", "宝物", "天逆珠", "定界罗盘"],
        "skill": ["功法", "神通", "法术", "本源", "意境"],
        "backstory": ["背景", "来历", "出身", "身世", "如何成为"],
        "cause_effect": ["原因", "因为", "为何", "为何会", "所以", "导致", "使得"]
    }

    # 实体识别模式
    ENTITY_PATTERNS = {
        "character": ["王林", "李慕婉", "司徒南", "藤化元", "清水", "周佚", "许立国", "拓森", "柳眉", "连道非"],
        "artifact": ["天逆珠", "定界罗盘", "因果鞭", "封界大阵"],
        "realm": ["凝气", "筑基", "结丹", "元婴", "化神", "婴变", "问鼎", "踏天"],
        "skill": ["本源", "意境", "杀戮本源", "雷霆本源", "因果"]
    }

    def __init__(self, llm_callback=None):
        self.llm_callback = llm_callback

    def analyze(self, question, context=None):
        """
        意图分析主入口

        返回：
        {
            "query_type": "causal_reasoning",
            "complexity": "complex",
            "entities": {"characters": ["王林"], ...},
            "primary_intent": "分析王林冷漠的原因",
            "requires_multihop": True,
            "dimensions": ["emotion", "combat", "relationship"]
        }
        """
        # 1. 识别查询类型
        query_type = self._classify_query_type(question)

        # 2. 分析复杂度
        complexity = self._analyze_complexity(question)

        # 3. 提取实体
        entities = self._extract_entities(question)

        # 4. 确定维度
        dimensions = self._identify_dimensions(question, complexity)

        # 5. 判断是否需要多跳
        requires_multihop = complexity in ("complex", "causal") or query_type in ("causal_reasoning", "multi_hop_reasoning")

        return {
            "query_type": query_type,
            "complexity": complexity,
            "entities": entities,
            "primary_intent": question,
            "requires_multihop": requires_multihop,
            "dimensions": dimensions
        }

    def _classify_query_type(self, question):
        """分类查询类型"""
        question_lower = question.lower()

        # 因果推理
        if any(kw in question for kw in ["为什么", "为何", "原因", "导致", "使得"]):
            if any(kw in question for kw in ["冷漠", "孤独", "杀伐", "疯狂"]):
                return "causal_reasoning"
            return "cause_effect"

        # 多跳推理
        if any(kw in question for kw in ["如何", "怎么", "怎样"]):
            if any(kw in question for kw in ["发展", "形成", "变成"]):
                return "multi_hop_reasoning"

        # 情感分析
        if any(kw in question for kw in ["心情", "情绪", "感受", "态度"]):
            return "emotion_analysis"

        # 关系查询
        if any(kw in question for kw in ["关系", "恩怨", "仇恨", "爱", "恨"]):
            return "relationship_query"

        # 时间线查询
        if any(kw in question for kw in ["历程", "发展", "何时", "顺序"]):
            return "timeline_query"

        # 战斗分析
        if any(kw in question for kw in ["战斗", "对决", "战力", "实力"]):
            return "combat_analysis"

        # 角色分析
        if any(kw in question for kw in ["性格", "为人", "怎样的人"]):
            return "character_analysis"

        # 世界观
        if any(kw in question for kw in ["天道", "法则", "规则", "修炼"]):
            return "worldbuilding_query"

        # 默认：事实查询
        return "fact_lookup"

    def _analyze_complexity(self, question):
        """分析问题复杂度"""
        # 因果关键词
        causal_keywords = ["为什么", "为何", "原因是什么", "形成的", "导致的"]
        # 多跳关键词
        multihop_keywords = ["如何", "怎么", "历程", "发展", "过程"]
        # 简单关键词
        simple_keywords = ["是什么", "是谁", "哪个", "什么是"]

        if any(kw in question for kw in causal_keywords):
            return "causal"
        if any(kw in question for kw in multihop_keywords):
            return "complex"
        if any(kw in question for kw in simple_keywords):
            return "simple"
        return "moderate"

    def _extract_entities(self, question):
        """提取实体"""
        entities = {
            "characters": [],
            "artifacts": [],
            "realms": [],
            "skills": []
        }

        for char in self.ENTITY_PATTERNS["character"]:
            if char in question:
                entities["characters"].append(char)

        for artifact in self.ENTITY_PATTERNS["artifact"]:
            if artifact in question:
                entities["artifacts"].append(artifact)

        for realm in self.ENTITY_PATTERNS["realm"]:
            if realm in question:
                entities["realms"].append(realm)

        for skill in self.ENTITY_PATTERNS["skill"]:
            if skill in question:
                entities["skills"].append(skill)

        return entities

    def _identify_dimensions(self, question, complexity):
        """识别需要的查询维度"""
        dimensions = set()

        for dim, keywords in self.DIMENSION_KEYWORDS.items():
            if any(kw in question for kw in keywords):
                dimensions.add(dim)

        # 如果没有识别到任何维度，默认加 basic_info
        if not dimensions:
            dimensions.add("basic_info")

        # 复杂度越高，补充更多维度
        if complexity == "causal":
            if "emotion" not in dimensions:
                dimensions.add("emotion")
            if "combat" not in dimensions:
                dimensions.add("combat")
            if "relationship" not in dimensions:
                dimensions.add("relationship")

        elif complexity == "complex":
            if "relationship" not in dimensions:
                dimensions.add("relationship")

        return list(dimensions)


class ToolRouter:
    """
    工具决策器

    职责：
    1. 根据查询计划决定使用哪些工具
    2. 确定查询顺序
    3. 处理工具间的依赖关系
    """

    # 工具能力映射
    TOOL_CAPABILITIES = {
        "sql": {
            "description": "结构化数据查询",
            "tables": {
                "xianni_character": "角色信息",
                "xianni_artifact": "法宝信息",
                "xianni_skill": "功法信息",
                "xianni_realm": "境界信息",
                "xianni_combat_record": "战斗记录",
                "xianni_character_realm_history": "境界历史"
            },
            "strengths": ["精确查询", "多表联查", "聚合计算"],
            "limitations": ["不支持语义理解", "需要预定义结构"]
        },
        "graph": {
            "description": "关系图谱查询",
            "strengths": ["关系遍历", "多跳路径", "社区发现"],
            "limitations": ["需要图结构数据", "不支持复杂计算"]
        },
        "vector": {
            "description": "向量语义检索",
            "strengths": ["语义相似", "上下文理解", "开放式查询"],
            "limitations": ["精确性较低", "需要向量化数据"]
        },
        "memory": {
            "description": "用户记忆",
            "strengths": ["个性化", "历史上下文"],
            "limitations": ["数据有限"]
        }
    }

    # 维度到工具的映射
    DIMENSION_TO_TOOLS = {
        "basic_info": ["sql"],
        "timeline": ["sql", "vector"],
        "relationship": ["graph", "sql"],
        "emotion": ["sql", "vector"],
        "combat": ["sql"],
        "realm": ["sql"],
        "artifact": ["sql", "vector"],
        "skill": ["sql", "vector"],
        "backstory": ["vector", "sql"],
        "cause_effect": ["sql", "graph", "vector"]
    }

    def route(self, dimensions, complexity):
        """
        工具路由

        输入：dimensions = ["emotion", "combat", "relationship"]
        返回：
        {
            "tools_needed": ["sql", "graph", "vector"],
            "execution_order": [
                {"step": 1, "tool": "sql", "targets": [...], "reason": "..."},
                ...
            ],
            "can_parallel": [[1, 2], [3]]
        }
        """
        tools_needed = set()

        for dim in dimensions:
            if dim in self.DIMENSION_TO_TOOLS:
                tools_needed.update(self.DIMENSION_TO_TOOLS[dim])

        # 确定执行顺序（考虑依赖关系）
        execution_order = self._build_execution_order(list(tools_needed), dimensions)

        # 确定可并行的步骤
        can_parallel = self._identify_parallel_opportunities(execution_order)

        return {
            "tools_needed": list(tools_needed),
            "execution_order": execution_order,
            "can_parallel": can_parallel
        }

    def _build_execution_order(self, tools, dimensions):
        """构建执行顺序"""
        order = []
        step = 1

        # SQL 通常先执行（获取基础数据）
        if "sql" in tools:
            sql_targets = self._get_sql_targets(dimensions)
            order.append({
                "step": step,
                "tool": "sql",
                "targets": sql_targets,
                "reason": "获取结构化基础数据"
            })
            step += 1

        # Graph 第二（需要实体ID）
        if "graph" in tools:
            order.append({
                "step": step,
                "tool": "graph",
                "targets": ["relationship_network"],
                "reason": "查询关系网络"
            })
            step += 1

        # Vector 最后（语义理解依赖基础数据）
        if "vector" in tools:
            vector_targets = self._get_vector_targets(dimensions)
            order.append({
                "step": step,
                "tool": "vector",
                "targets": vector_targets,
                "reason": "语义检索补充"
            })
            step += 1

        # Memory 最后（个性化上下文）
        if "memory" in tools:
            order.append({
                "step": step,
                "tool": "memory",
                "targets": ["user_preferences", "history"],
                "reason": "获取用户记忆"
            })

        return order

    def _get_sql_targets(self, dimensions):
        """获取SQL查询目标表"""
        targets = []
        if "basic_info" in dimensions or "realm" in dimensions:
            targets.append("xianni_character")
        if "combat" in dimensions:
            targets.append("xianni_combat_record")
        if "timeline" in dimensions:
            targets.append("xianni_character_realm_history")
        if "artifact" in dimensions:
            targets.append("xianni_artifact")
        if "skill" in dimensions:
            targets.append("xianni_skill")
        return targets if targets else ["xianni_character"]

    def _get_vector_targets(self, dimensions):
        """获取向量检索目标"""
        targets = []
        if "backstory" in dimensions:
            targets.append("story_background")
        if "emotion" in dimensions:
            targets.append("emotion_context")
        if "cause_effect" in dimensions:
            targets.append("causal_events")
        return targets if targets else ["general"]

    def _identify_parallel_opportunities(self, execution_order):
        """识别可并行的步骤"""
        # SQL 查询之间可以并行（不同表）
        # Vector 查询之间可以并行
        # Graph 查询通常需要串行

        parallel_groups = []

        sql_steps = [s for s in execution_order if s["tool"] == "sql"]
        if len(sql_steps) > 1:
            parallel_groups.append([s["step"] for s in sql_steps])

        vector_steps = [s for s in execution_order if s["tool"] == "vector"]
        if len(vector_steps) > 1:
            parallel_groups.append([s["step"] for s in vector_steps])

        return parallel_groups


class SchemaAwareNL2SQL:
    """
    Schema感知NL2SQL

    核心：不是让LLM直接写SQL，而是先提供：
    1. 表结构
    2. 字段解释
    3. 外键关系
    4. 查询限制

    然后再生成SQL
    """

    # 数据库Schema
    DATABASE_SCHEMA = {
        "xianni_character": {
            "description": "角色信息表",
            "primary_key": "id",
            "fields": {
                "id": {"type": "INT", "description": "主键"},
                "name": {"type": "VARCHAR", "description": "角色名"},
                "alias": {"type": "VARCHAR", "description": "别名"},
                "relation_to_wanglin": {"type": "VARCHAR", "description": "与王林的关系"},
                "race": {"type": "VARCHAR", "description": "种族"},
                "personality": {"type": "VARCHAR", "description": "性格特点"},
                "background": {"type": "TEXT", "description": "背景故事"}
            }
        },
        "xianni_combat_record": {
            "description": "战斗记录表",
            "primary_key": "id",
            "foreign_keys": {
                "attacker_id": "xianni_character.id",
                "defender_id": "xianni_character.id"
            },
            "fields": {
                "id": {"type": "INT", "description": "主键"},
                "attacker_id": {"type": "INT", "description": "攻击者ID"},
                "defender_id": {"type": "INT", "description": "防御者ID"},
                "attacker_name": {"type": "VARCHAR", "description": "攻击者名"},
                "defender_name": {"type": "VARCHAR", "description": "防御者名"},
                "result": {"type": "VARCHAR", "description": "战斗结果"},
                "chapter": {"type": "VARCHAR", "description": "章节"},
                "description": {"type": "TEXT", "description": "战斗描述"}
            }
        },
        "xianni_character_realm_history": {
            "description": "角色境界历史表",
            "primary_key": "id",
            "foreign_keys": {
                "char_id": "xianni_character.id"
            },
            "fields": {
                "id": {"type": "INT", "description": "主键"},
                "char_id": {"type": "INT", "description": "角色ID"},
                "realm_name": {"type": "VARCHAR", "description": "境界名"},
                "start_chapter": {"type": "VARCHAR", "description": "开始章节"},
                "end_chapter": {"type": "VARCHAR", "description": "结束章节"}
            }
        }
    }

    # Schema Graph（表关系图谱）
    SCHEMA_GRAPH = """
    表关系图谱：
    
    xianni_character (角色)
           ↑
           │ (1:N)
           │
    xianni_character_realm_history (境界历史)
           ↑
           │ (1:N)
           │
    xianni_combat_record (战斗记录)
           ↑
           │ (N:1)
           │
    xianni_character ←──────── xianni_character
    (攻击者)                    (防御者)
    """

    def __init__(self, llm_callback=None):
        self.llm_callback = llm_callback

    def generate_sql(self, question, tables_needed, context=None):
        """
        生成SQL

        不是直接让LLM写SQL，而是：
        1. 提供完整Schema
        2. 让LLM分析需要什么
        3. 生成SQL
        """
        schema_info = self._build_schema_info(tables_needed)

        prompt = f"""任务：根据用户问题生成SQL查询

{schema_info}

用户问题：{question}

要求：
1. 只返回SQL语句，不要其他文字
2. 使用表的全名（如 xianni_character）
3. 注意外键关联
4. SQL要能实际执行"""

        if self.llm_callback:
            try:
                sql = self.llm_callback("你是一个SQL专家", prompt)
                # 清理返回结果
                sql = self._clean_sql(sql)
                return sql
            except:
                return None

        return None

    def _build_schema_info(self, tables_needed):
        """构建Schema信息"""
        info = ["【数据库Schema】"]

        for table in tables_needed:
            if table in self.DATABASE_SCHEMA:
                schema = self.DATABASE_SCHEMA[table]
                info.append(f"\n表：{table}")
                info.append(f"说明：{schema['description']}")
                info.append("字段：")
                for field, props in schema["fields"].items():
                    info.append(f"  - {field} ({props['type']}): {props['description']}")

                if "foreign_keys" in schema:
                    info.append("外键：")
                    for fk, ref in schema["foreign_keys"].items():
                        info.append(f"  - {fk} → {ref}")

        info.append("\n" + self.SCHEMA_GRAPH)

        return "\n".join(info)

    def _clean_sql(self, sql):
        """清理SQL结果"""
        # 移除 markdown 代码块
        if "```sql" in sql:
            sql = sql.split("```sql")[1].split("```")[0]
        elif "```" in sql:
            sql = sql.split("```")[1].split("```")[0]

        # 移除多余空白
        sql = " ".join(sql.split())

        return sql.strip()


class EvidenceChainBuilder:
    """
    证据链构建器

    核心思想：查询不是查数据，而是查"认知证据"

    用户问题"为什么王林越来越冷漠"，
    系统真正做的是：找能证明"冷漠形成"的证据
    """

    def __init__(self, llm_callback=None):
        self.llm_callback = llm_callback

    def build(self, claim, evidence_data):
        """
        构建证据链

        输入：
        - claim: 主张（如"王林后期越来越冷漠"）
        - evidence_data: 证据数据（多源查询结果）

        输出：
        {
            "claim": "...",
            "evidence": [...],
            "reasoning_chain": [...],
            "confidence": 0.85
        }
        """
        # 1. 提取证据
        evidence_list = self._extract_evidence(evidence_data)

        # 2. 构建推理链
        reasoning_chain = self._build_reasoning_chain(claim, evidence_list)

        # 3. 计算置信度
        confidence = self._calculate_confidence(evidence_list, reasoning_chain)

        return {
            "claim": claim,
            "evidence": evidence_list,
            "reasoning_chain": reasoning_chain,
            "confidence": confidence
        }

    def _extract_evidence(self, evidence_data):
        """从多源数据中提取证据"""
        evidence = []

        if isinstance(evidence_data, dict):
            for source, data in evidence_data.items():
                if not data:
                    continue

                if isinstance(data, list):
                    for item in data[:3]:
                        evidence.append({
                            "source": source,
                            "content": self._format_evidence_item(item)
                        })
                elif isinstance(data, dict):
                    evidence.append({
                        "source": source,
                        "content": self._format_evidence_item(data)
                    })

        return evidence

    def _format_evidence_item(self, item):
        """格式化证据项"""
        if isinstance(item, dict):
            parts = []
            for k, v in item.items():
                if v and k not in ["id", "primary_key"]:
                    parts.append(f"{k}:{v}")
            return " | ".join(parts[:5])  # 最多5个字段
        return str(item)[:200]

    def _build_reasoning_chain(self, claim, evidence_list):
        """构建推理链"""
        if not self.llm_callback:
            return [f"基于 {len(evidence_list)} 条证据推断"]

        evidence_text = "\n".join(
            f"{i+1}. [{e['source']}] {e['content']}"
            for i, e in enumerate(evidence_list)
        )

        prompt = f"""主张：{claim}

证据：
{evidence_text}

请构建推理链，解释这些证据如何支持主张。
返回JSON数组格式，每个元素是一步推理。
示例：["失去爱人(证据1) → 内心封闭(推断)", "长期杀戮(证据2) → 情感麻木(推断)"]

只返回JSON数组，不要其他文字。"""

        try:
            result = self.llm_callback("你是一个推理专家", prompt)
            if "```json" in result:
                result = result.split("```json")[1].split("```")[0]
            return json.loads(result.strip())
        except:
            return [f"基于 {len(evidence_list)} 条证据推断"]

    def _calculate_confidence(self, evidence_list, reasoning_chain):
        """计算置信度"""
        # 基础分数
        score = 0.3

        # 证据数量加分
        if len(evidence_list) >= 3:
            score += 0.2
        if len(evidence_list) >= 5:
            score += 0.1

        # 多源证据加分
        sources = set(e["source"] for e in evidence_list)
        if len(sources) >= 2:
            score += 0.15
        if len(sources) >= 3:
            score += 0.1

        # 推理链完整性加分
        if len(reasoning_chain) >= 2:
            score += 0.1

        return min(score, 0.95)  # 最高0.95


class CognitiveQueryEngine:
    """
    认知查询引擎 - 真正核心

    架构：
    IntentAnalyzer → QueryPlanner → ToolRouter → Multi-Source Query
                                                              ↓
                                            EvidenceChain ← Reasoning Engine
                                                              ↓
                                                            Output

    职责：
    1. 理解问题（IntentAnalyzer）
    2. 生成查询计划（QueryPlanner）
    3. 路由工具（ToolRouter）
    4. 执行多源查询
    5. 构建证据链（EvidenceChainBuilder）
    6. 因果推理（ReasoningEngine）
    7. 人格化输出
    """

    def __init__(self, world_manager, llm_callback=None, orchestrator=None, graph_store=None):
        self.world_manager = world_manager
        self.llm_callback = llm_callback
        self.orchestrator = orchestrator
        self.graph_store = graph_store

        # 初始化各组件
        self.intent_analyzer = IntentAnalyzer(llm_callback=llm_callback)
        self.tool_router = ToolRouter()
        self.nl2sql = SchemaAwareNL2SQL(llm_callback=llm_callback)
        self.evidence_builder = EvidenceChainBuilder(llm_callback=llm_callback)

        # 多源查询执行器
        self.sql_executor = SQLQueryExecutor(world_manager)
        self.graph_executor = GraphQueryExecutor(graph_store)
        self.vector_executor = VectorQueryExecutor(orchestrator)

    def query(self, question, context=None):
        """
        认知查询主入口

        完整流程：
        1. 意图分析
        2. 查询规划
        3. 工具路由
        4. 多源查询
        5. 证据链构建
        6. 推理
        7. 人格化输出

        返回：
        {
            "answer": "...",
            "intent": {...},
            "plan": {...},
            "evidence_chain": {...},
            "reasoning_depth": 3
        }
        """
        # 1. 意图分析
        intent_result = self.intent_analyzer.analyze(question, context)

        # 2. 生成查询计划
        plan = self._generate_plan(question, intent_result)

        # 3. 执行多源查询
        query_results = self._execute_multisource_query(plan, intent_result)

        # 4. 构建证据链
        evidence_chain = self.evidence_builder.build(question, query_results)

        # 5. 推理生成回答
        answer = self._reason_and_answer(question, intent_result, query_results, evidence_chain)

        return {
            "answer": answer,
            "intent": intent_result,
            "plan": plan,
            "evidence_chain": evidence_chain,
            "reasoning_depth": len(plan.get("execution_order", []))
        }

    def _generate_plan(self, question, intent_result):
        """生成查询计划"""
        # 工具路由
        route_result = self.tool_router.route(
            intent_result["dimensions"],
            intent_result["complexity"]
        )

        # 生成NL2SQL（如果需要）
        sql_generated = None
        if "sql" in route_result["tools_needed"]:
            sql_targets = route_result["execution_order"][0].get("targets", [])
            sql_generated = self.nl2sql.generate_sql(question, sql_targets)

        return {
            "query_type": intent_result["query_type"],
            "complexity": intent_result["complexity"],
            "dimensions": intent_result["dimensions"],
            "tools_needed": route_result["tools_needed"],
            "execution_order": route_result["execution_order"],
            "sql": sql_generated,
            "entities": intent_result["entities"]
        }

    def _execute_multisource_query(self, plan, intent_result):
        """执行多源查询"""
        results = {}

        for step in plan["execution_order"]:
            tool = step["tool"]
            targets = step["targets"]
            entities = plan.get("entities", {})

            if tool == "sql":
                sql_results = self.sql_executor.execute(
                    targets,
                    entities,
                    plan.get("sql")
                )
                results["sql"] = sql_results

            elif tool == "graph":
                graph_results = self.graph_executor.execute(
                    targets,
                    entities
                )
                results["graph"] = graph_results

            elif tool == "vector":
                vector_results = self.vector_executor.execute(
                    targets,
                    entities,
                    intent_result["primary_intent"]
                )
                results["vector"] = vector_results

        return results

    def _reason_and_answer(self, question, intent_result, query_results, evidence_chain):
        """推理并生成回答"""
        if not self.llm_callback:
            return self._fallback_answer(evidence_chain)

        # 构建推理上下文
        reasoning_context = self._build_reasoning_context(
            question, intent_result, query_results, evidence_chain
        )

        # 生成回答
        answer = self.llm_callback(
            "你是一个修仙世界的推理专家，以王林的口吻回答问题。",
            reasoning_context
        )

        # 截断到合理长度
        if len(answer) > 500:
            answer = answer[:497] + "..."

        return answer

    def _build_reasoning_context(self, question, intent_result, query_results, evidence_chain):
        """构建推理上下文"""
        context_parts = [f"问题：{question}"]

        # 添加证据链
        if evidence_chain.get("evidence"):
            context_parts.append("\n【收集到的证据】")
            for e in evidence_chain["evidence"][:5]:
                context_parts.append(f"- [{e['source']}] {e['content']}")

        # 添加推理链
        if evidence_chain.get("reasoning_chain"):
            context_parts.append("\n【推理链】")
            for i, step in enumerate(evidence_chain["reasoning_chain"][:5], 1):
                context_parts.append(f"{i}. {step}")

        # 添加置信度
        confidence = evidence_chain.get("confidence", 0)
        if confidence > 0:
            context_parts.append(f"\n【置信度】{confidence:.0%}")

        # 添加人格要求
        context_parts.append("\n\n请以王林冷漠深邃的口吻，基于以上证据链回答。言简意赅。")

        return "\n".join(context_parts)

    def _fallback_answer(self, evidence_chain):
        """降级回答"""
        evidence = evidence_chain.get("evidence", [])
        if evidence:
            return f"（目光深邃）此事... {'；'.join(e['content'] for e in evidence[:3])}"
        return "（淡然）此问题，吾需细想。"


class SQLQueryExecutor:
    """SQL查询执行器"""

    def __init__(self, world_manager):
        self.world_manager = world_manager

    def execute(self, tables, entities, sql=None):
        """执行SQL查询"""
        results = []

        for table in tables:
            if table == "xianni_character":
                # 查询角色
                characters = entities.get("characters", [])
                if characters:
                    for char in characters[:1]:  # 只查第一个
                        result = self.world_manager.db.query_character(char)
                        if result:
                            results.append(result)
                else:
                    result = self.world_manager.db.query_all_characters()
                    if result:
                        results.extend(result.values())

            elif table == "xianni_combat_record":
                characters = entities.get("characters", [])
                if characters:
                    for char in characters[:1]:
                        char_info = self.world_manager.db.query_character(char)
                        if char_info and char_info.get("id"):
                            result = self.world_manager.db.query_combat(attacker_id=char_info["id"])
                            if result:
                                results.extend(result)

            elif table == "xianni_character_realm_history":
                characters = entities.get("characters", [])
                if characters:
                    for char in characters[:1]:
                        char_info = self.world_manager.db.query_character(char)
                        if char_info and char_info.get("id"):
                            result = self.world_manager.db.query_realm_history(char_info["id"])
                            if result:
                                results.extend(result)

            elif table == "xianni_artifact":
                artifacts = entities.get("artifacts", [])
                if artifacts:
                    for artifact in artifacts[:1]:
                        result = self.world_manager.db.query_artifact(artifact)
                        if result:
                            results.append(result)

        return results if results else []


class GraphQueryExecutor:
    """图谱查询执行器"""

    def __init__(self, graph_store):
        self.graph_store = graph_store

    def execute(self, targets, entities):
        """执行图谱查询"""
        results = []

        if not self.graph_store:
            return results

        characters = entities.get("characters", [])

        if "relationship_network" in targets:
            if len(characters) >= 2:
                # 查询两个角色间的关系
                rel = self.graph_store.get_relationship(characters[0], characters[1])
                if rel:
                    results.append(rel)
            elif len(characters) == 1:
                # 查询角色的关系网络
                neighbors = self.graph_store.get_neighbors(characters[0], depth=2)
                if neighbors:
                    results.extend(neighbors)

        return results


class VectorQueryExecutor:
    """向量查询执行器"""

    def __init__(self, orchestrator):
        self.orchestrator = orchestrator

    def execute(self, targets, entities, query):
        """执行向量查询"""
        results = []

        if not self.orchestrator:
            return results

        # 使用原问题作为查询
        try:
            search_results = self.orchestrator.retrieve(query, top_k=5)
            contexts = search_results.get("contexts", [])
            if contexts:
                for ctx in contexts[:3]:
                    results.append({
                        "chapter": ctx.get("chapter", ""),
                        "text": ctx.get("text", "")[:300]
                    })
        except:
            pass

        return results


# ========== 保留原有的 QueryPlanner 兼容接口 ==========

class QueryPlanner:
    """
    查询规划器 - 兼容接口

    内部委托给 CognitiveQueryEngine
    """

    def __init__(self, world_manager, llm_callback=None, orchestrator=None, graph_store=None):
        self.world_manager = world_manager
        self.llm_callback = llm_callback
        self.orchestrator = orchestrator
        self.graph_store = graph_store

        # 初始化认知查询引擎
        self.cognitive_engine = CognitiveQueryEngine(
            world_manager=world_manager,
            llm_callback=llm_callback,
            orchestrator=orchestrator,
            graph_store=graph_store
        )

    def plan(self, question, context=None):
        """生成查询计划（兼容旧接口）"""
        result = self.cognitive_engine.query(question, context)

        # 返回兼容格式
        return {
            "query_type": result["intent"]["query_type"],
            "complexity": result["intent"]["complexity"],
            "dimensions": result["intent"]["dimensions"],
            "execution_plan": self._build_execution_plan(result["plan"]),
            "requires_join": len(result["intent"]["dimensions"]) > 1,
            "evidence_chain": [e["content"] for e in result["evidence_chain"].get("evidence", [])],
            "reasoning_depth": result["reasoning_depth"]
        }

    def _build_execution_plan(self, plan):
        """构建执行计划（兼容格式）"""
        execution_plan = []

        for step in plan.get("execution_order", []):
            for target in step.get("targets", []):
                execution_plan.append({
                    "step": step["step"],
                    "tool": step["tool"],
                    "target": target,
                    "purpose": step.get("reason", ""),
                    "dimension": step["tool"]
                })

        return execution_plan

    def execute_plan(self, plan, entities=None):
        """执行查询计划（兼容旧接口）"""
        result = self.cognitive_engine.query(
            plan.get("primary_intent", ""),
            {"entities": entities}
        )

        return {
            "sql_results": result["evidence_chain"].get("evidence", []),
            "graph_results": [],
            "vector_results": [],
            "evidence": {}
        }

    def reason(self, plan, execution_results, question):
        """推理（兼容旧接口）"""
        return result["answer"] if "answer" in dir() else None
