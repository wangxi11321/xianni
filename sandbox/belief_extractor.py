"""
Belief Extractor - LLM-driven extraction of cognitive beliefs from Mode2/3 conversations.

Analyzes conversation transcripts to identify statements worth promoting to long-term cognition.
"""
import json
from typing import Optional
from cognition.belief_types import BeliefCandidate, CognitionDimension


# Prompt template for belief extraction
EXTRACTION_PROMPT = """你是一个认知分析助手。分析以下对话，提取其中可能成为长期认知的陈述。

需要提取的认知类型：
1. 文明体系：对不同世界/文明的规则、组织形式的理解
2. 价值观：关于善恶、公平、利益的判断
3. 自我认知：对自身身份、行为模式的反思
4. 用户认知：对对话用户的理解
5. 世界映射：跨世界概念对应关系
6. 现实规律：对现实世界的通用理解
7. 推理结论：从证据链中得出的具体结论

要求：
- 只提取有普遍意义的认知，不是具体事实
- 例："宗门本质上是资源垄断组织" ✓（普遍认知）
- 例："藤化元在第100章死了" ✗（具体事实，不值得长期记忆）
- 每条认知给出初始置信度(0.3-0.9)

返回JSON格式（只返回JSON，不要其他文字）：
[
  {{
    "content": "认知内容",
    "dimension": "civilization|values|self|user|world_mapping|reality|inference",
    "sub_dimension": "二级分类（可选）",
    "initial_confidence": 0.7,
    "reason": "为什么值得记住"
  }}
]

如果没有值得提取的认知，返回空数组 []。

对话内容：
{conversation}"""


class BeliefExtractor:
    """Extracts belief candidates from conversation transcripts using LLM."""

    def __init__(self, llm_callback):
        """
        Args:
            llm_callback: function(system_prompt, user_prompt) -> str
        """
        self._llm = llm_callback

    def extract(self, conversation: str) -> list[BeliefCandidate]:
        """
        Extract belief candidates from a conversation transcript.

        Args:
            conversation: The full conversation text (user + assistant turns)

        Returns:
            List of BeliefCandidate objects
        """
        prompt = EXTRACTION_PROMPT.format(conversation=conversation[:3000])
        system = "你是认知分析专家，从对话中提取有价值的长期认知。"

        try:
            result = self._llm(system, prompt)
            candidates = self._parse_result(result)
            return candidates
        except Exception as e:
            print(f"[BeliefExtractor] Extraction failed: {e}")
            return []

    def _parse_result(self, raw: str) -> list[BeliefCandidate]:
        """Parse LLM JSON output into BeliefCandidate list."""
        # Extract JSON from markdown code blocks if present
        cleaned = raw.strip()
        if "```json" in cleaned:
            cleaned = cleaned.split("```json")[1].split("```")[0]
        elif "```" in cleaned:
            cleaned = cleaned.split("```")[1].split("```")[0]

        data = json.loads(cleaned.strip())

        candidates = []
        for item in data:
            try:
                dim = CognitionDimension(item.get("dimension", "inference"))
                candidate = BeliefCandidate(
                    content=item["content"],
                    dimension=dim,
                    sub_dimension=item.get("sub_dimension"),
                    initial_confidence=float(item.get("initial_confidence", 0.5)),
                )
                # Store extraction metadata
                candidate.metadata["reason"] = item.get("reason", "")
                candidates.append(candidate)
            except (KeyError, ValueError) as e:
                print(f"[BeliefExtractor] Skipping invalid item: {e}")

        return candidates

    def extract_manual(self, content: str, dimension: CognitionDimension = None,
                       sub_dimension: str = None) -> list[BeliefCandidate]:
        """
        Create a belief candidate from a manually submitted statement.

        For when a user says "记住这个：XXX"
        """
        if dimension is None:
            # Try to auto-classify
            dimension = self._classify_dimension(content)

        return [BeliefCandidate(
            content=content,
            dimension=dimension,
            sub_dimension=sub_dimension,
            initial_confidence=0.6,  # Manual submissions start with moderate confidence
            source_type="user_manual",
        )]

    def _classify_dimension(self, content: str) -> CognitionDimension:
        """Simple keyword-based dimension classification fallback."""
        content_lower = content.lower()

        # World mapping keywords
        if any(kw in content_lower for kw in ["相当于", "类似于", "就像", "等于", "映射"]):
            return CognitionDimension.WORLD_MAPPING

        # Values keywords
        if any(kw in content_lower for kw in ["应该", "公平", "善恶", "对错", "值得", "本质"]):
            return CognitionDimension.VALUES

        # Self cognition
        if any(kw in content_lower for kw in ["我", "吾", "自己", "性格", "行为"]):
            if any(kw in content_lower for kw in ["反思", "发现", "意识"]):
                return CognitionDimension.SELF

        # User cognition
        if any(kw in content_lower for kw in ["你", "用户", "喜欢", "偏好", "总是"]):
            return CognitionDimension.USER

        # Civilization
        if any(kw in content_lower for kw in ["社会", "组织", "宗门", "制度", "体系", "结构"]):
            return CognitionDimension.CIVILIZATION

        # Reality
        if any(kw in content_lower for kw in ["现实", "规律", "本质上", "决定", "导致"]):
            return CognitionDimension.REALITY

        # Default: inference
        return CognitionDimension.INFERENCE
