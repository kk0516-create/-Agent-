"""
技术债务优先级评估与重构提案 Agent
完整可运行版本 - 使用 LangGraph 实现多 Agent 协作
"""

import os
import json
import uuid
from datetime import datetime
from typing import TypedDict, List, Dict, Any, Annotated
from dataclasses import dataclass
from enum import Enum

# ============================================================
# 第一部分：模拟数据（无需外部依赖，可直接运行）
# ============================================================

class ModuleComplexity(Enum):
    """圈复杂度等级"""
    LOW = "low"        # < 10
    MEDIUM = "medium"  # 10-20
    HIGH = "high"      # 20-35
    VERY_HIGH = "very_high"  # > 35


@dataclass
class CodeModule:
    """代码模块数据结构"""
    id: str
    name: str
    file_path: str
    complexity_score: int  # 圈复杂度
    line_count: int
    test_coverage: float  # 0-100
    dependency_count: int  # 依赖数（被多少模块依赖）
    last_modified_days: int  # 最后修改距今天数
    bug_count_last_30d: int  # 近30天缺陷数
    business_impact: str  # low / medium / high / critical
    is_payment_related: bool
    upstream_services: List[str]  # 上游服务依赖数


@dataclass
class TechnicalDebtItem:
    """技术债务项"""
    module_id: str
    module_name: str
    debt_score: float  # 0-100，越高越紧急
    risk_level: str  # critical / high / medium / low
    reasoning: List[str]  # 推理步骤
    estimated_fix_days: int
    roi_score: float  # ROI评分
    recommendation: str
    confidence: float  # 置信度


# 模拟的代码仓库数据（6个模块示例）
MOCK_MODULES = [
    CodeModule(
        id="mod_001",
        name="payment_gateway",
        file_path="/src/payment/gateway.py",
        complexity_score=42,
        line_count=850,
        test_coverage=35,
        dependency_count=8,
        last_modified_days=120,
        bug_count_last_30d=6,
        business_impact="critical",
        is_payment_related=True,
        upstream_services=["order_api", "user_api", "checkout", "subscription", "refund", "reporting"]
    ),
    CodeModule(
        id="mod_002",
        name="user_authentication",
        file_path="/src/auth/auth.py",
        complexity_score=28,
        line_count=420,
        test_coverage=62,
        dependency_count=12,
        last_modified_days=45,
        bug_count_last_30d=2,
        business_impact="high",
        is_payment_related=False,
        upstream_services=["all_services_with_auth"]
    ),
    CodeModule(
        id="mod_003",
        name="reporting_module",
        file_path="/src/reports/generator.py",
        complexity_score=18,
        line_count=320,
        test_coverage=78,
        dependency_count=2,
        last_modified_days=90,
        bug_count_last_30d=1,
        business_impact="medium",
        is_payment_related=False,
        upstream_services=["internal_admin"]
    ),
    CodeModule(
        id="mod_004",
        name="legacy_inventory",
        file_path="/src/legacy/inventory.py",
        complexity_score=55,
        line_count=1200,
        test_coverage=12,
        dependency_count=4,
        last_modified_days=365,
        bug_count_last_30d=3,
        business_impact="medium",
        is_payment_related=False,
        upstream_services=["order_api", "warehouse"]
    ),
    CodeModule(
        id="mod_005",
        name="notification_service",
        file_path="/src/notify/sender.py",
        complexity_score=22,
        line_count=280,
        test_coverage=55,
        dependency_count=5,
        last_modified_days=30,
        bug_count_last_30d=4,
        business_impact="high",
        is_payment_related=False,
        upstream_services=["order_api", "user_api", "payment_gateway"]
    ),
    CodeModule(
        id="mod_006",
        name="config_manager",
        file_path="/src/config/manager.py",
        complexity_score=8,
        line_count=150,
        test_coverage=85,
        dependency_count=10,
        last_modified_days=15,
        bug_count_last_30d=0,
        business_impact="low",
        is_payment_related=False,
        upstream_services=["all_services"]
    ),
]

# ============================================================
# 第二部分：定义 Agent 状态与工具函数
# ============================================================

class AgentState(TypedDict):
    """Agent 全局状态"""
    modules: List[Dict[str, Any]]  # 待评估模块
    scanned_modules: List[Dict[str, Any]]  # 已扫描模块
    debt_analysis: List[Dict[str, Any]]  # 债务分析结果
    priority_list: List[Dict[str, Any]]  # 优先级排序
    proposal: Dict[str, Any]  # 最终提案
    current_step: str
    errors: List[str]


def module_to_dict(module: CodeModule) -> Dict[str, Any]:
    """将 CodeModule 转换为字典"""
    return {
        "id": module.id,
        "name": module.name,
        "file_path": module.file_path,
        "complexity_score": module.complexity_score,
        "line_count": module.line_count,
        "test_coverage": module.test_coverage,
        "dependency_count": module.dependency_count,
        "last_modified_days": module.last_modified_days,
        "bug_count_last_30d": module.bug_count_last_30d,
        "business_impact": module.business_impact,
        "is_payment_related": module.is_payment_related,
        "upstream_services_count": len(module.upstream_services),
    }


def get_complexity_rating(score: int) -> str:
    """根据圈复杂度返回评级"""
    if score > 35:
        return "very_high"
    elif score > 20:
        return "high"
    elif score > 10:
        return "medium"
    else:
        return "low"


# ============================================================
# 第三部分：Agent 节点函数（核心推理逻辑）
# ============================================================

def scanner_agent(state: AgentState) -> AgentState:
    """
    扫描 Agent
    职责：分析代码仓库，提取技术债务指标
    """
    print("\n🔍 [Scanner Agent] 开始扫描代码仓库...")
    
    scanned = []
    for module in MOCK_MODULES:
        module_dict = module_to_dict(module)
        
        # 添加衍生指标
        module_dict["complexity_rating"] = get_complexity_rating(module.complexity_score)
        module_dict["coverage_status"] = "critical" if module.test_coverage < 40 else "warning" if module.test_coverage < 70 else "good"
        module_dict["bug_density"] = module.bug_count_last_30d / (module.line_count / 1000) if module.line_count > 0 else 0
        
        scanned.append(module_dict)
    
    state["scanned_modules"] = scanned
    state["current_step"] = "scanned"
    print(f"   ✅ 扫描完成，共 {len(scanned)} 个模块")
    
    return state


def analysis_agent(state: AgentState) -> AgentState:
    """
    分析 Agent（长链推理）
    职责：对每个模块进行深度债务分析，输出推理链
    """
    print("\n🧠 [Analysis Agent] 开始技术债务分析（长链推理）...")
    
    debt_analysis = []
    
    for module in state["scanned_modules"]:
        reasoning = []
        debt_score = 0
        
        # 推理步骤 1：复杂度评估
        if module["complexity_score"] > 35:
            reasoning.append(f"1) 圈复杂度为 {module['complexity_score']}（>35），属于极高复杂度，难以维护和测试")
            debt_score += 30
        elif module["complexity_score"] > 20:
            reasoning.append(f"1) 圈复杂度为 {module['complexity_score']}（20-35），属于高复杂度")
            debt_score += 20
        elif module["complexity_score"] > 10:
            reasoning.append(f"1) 圈复杂度为 {module['complexity_score']}（10-20），中等复杂度")
            debt_score += 10
        
        # 推理步骤 2：测试覆盖率评估
        if module["test_coverage"] < 40:
            reasoning.append(f"2) 测试覆盖率仅 {module['test_coverage']}%（<40%），重构风险极高")
            debt_score += 25
        elif module["test_coverage"] < 60:
            reasoning.append(f"2) 测试覆盖率 {module['test_coverage']}%（40-60%），覆盖率不足")
            debt_score += 15
        
        # 推理步骤 3：调用链热度（上游依赖数）
        if module["upstream_services_count"] > 5:
            reasoning.append(f"3) 被 {module['upstream_services_count']} 个上游服务依赖，影响范围广")
            debt_score += 20
        elif module["upstream_services_count"] > 2:
            reasoning.append(f"3) 被 {module['upstream_services_count']} 个上游服务依赖")
            debt_score += 10
        
        # 推理步骤 4：缺陷频率
        if module["bug_count_last_30d"] >= 5:
            reasoning.append(f"4) 近30天发生 {module['bug_count_last_30d']} 次缺陷，稳定性差")
            debt_score += 20
        elif module["bug_count_last_30d"] >= 2:
            reasoning.append(f"4) 近30天发生 {module['bug_count_last_30d']} 次缺陷")
            debt_score += 10
        
        # 推理步骤 5：业务价值评估
        if module["business_impact"] == "critical":
            reasoning.append(f"5) 业务影响等级为 critical，属于核心业务模块")
            debt_score += 25
        elif module["business_impact"] == "high":
            reasoning.append(f"5) 业务影响等级为 high")
            debt_score += 15
        elif module["business_impact"] == "medium":
            reasoning.append(f"5) 业务影响等级为 medium")
            debt_score += 5
        
        # 推理步骤 6：支付相关特殊权重
        if module["is_payment_related"]:
            reasoning.append(f"6) 支付相关模块，资金安全敏感，优先级提升")
            debt_score += 20
        
        # 推理步骤 7：代码陈旧度
        if module["last_modified_days"] > 180:
            reasoning.append(f"7) 已 {module['last_modified_days']} 天未修改，可能存在隐藏技术债")
            debt_score += 10
        elif module["last_modified_days"] > 90:
            reasoning.append(f"7) 已 {module['last_modified_days']} 天未修改")
            debt_score += 5
        
        # 标准化 debt_score 到 0-100
        debt_score = min(100, debt_score)
        
        # 确定风险等级
        if debt_score >= 70:
            risk_level = "critical"
        elif debt_score >= 50:
            risk_level = "high"
        elif debt_score >= 30:
            risk_level = "medium"
        else:
            risk_level = "low"
        
        # 估算修复天数（基于代码行数和复杂度）
        estimated_days = max(1, int(module["line_count"] / 100 + module["complexity_score"] / 10))
        
        # ROI 评分（债务得分 / 修复天数）
        roi_score = debt_score / estimated_days
        
        # 最终建议
        if risk_level in ["critical", "high"]:
            recommendation = "immediate_reconstruction" if module["is_payment_related"] else "plan_next_sprint"
        elif risk_level == "medium":
            recommendation = "schedule_for_backlog"
        else:
            recommendation = "monitor_only"
        
        debt_analysis.append({
            "module_id": module["id"],
            "module_name": module["name"],
            "debt_score": round(debt_score, 1),
            "risk_level": risk_level,
            "reasoning": reasoning,
            "estimated_fix_days": estimated_days,
            "roi_score": round(roi_score, 2),
            "recommendation": recommendation,
            "confidence": 85 if len(reasoning) >= 5 else 70,
        })
    
    state["debt_analysis"] = debt_analysis
    state["current_step"] = "analyzed"
    
    # 打印分析摘要
    print(f"   ✅ 分析完成")
    for item in debt_analysis[:3]:
        print(f"      - {item['module_name']}: debt_score={item['debt_score']}, risk={item['risk_level']}, fix_days={item['estimated_fix_days']}")
    
    return state


def priority_agent(state: AgentState) -> AgentState:
    """
    优先级排序 Agent
    职责：对债务项进行排序，输出优先级列表
    """
    print("\n📊 [Priority Agent] 开始优先级排序...")
    
    # 按债务得分排序
    sorted_debt = sorted(state["debt_analysis"], key=lambda x: x["debt_score"], reverse=True)
    
    # 添加优先级编号
    for idx, item in enumerate(sorted_debt):
        item["priority_rank"] = idx + 1
        if idx == 0:
            item["priority_label"] = "P0 - 立即处理"
        elif idx <= 2:
            item["priority_label"] = "P1 - 本迭代处理"
        elif idx <= 4:
            item["priority_label"] = "P2 - 下个迭代"
        else:
            item["priority_label"] = "P3 - 排入Backlog"
    
    state["priority_list"] = sorted_debt
    state["current_step"] = "prioritized"
    
    print(f"   ✅ 排序完成，最高优先级: {sorted_debt[0]['module_name']} (score={sorted_debt[0]['debt_score']})")
    
    return state


def proposal_agent(state: AgentState) -> AgentState:
    """
    提案生成 Agent
    职责：生成重构提案文档
    """
    print("\n📝 [Proposal Agent] 开始生成重构提案...")
    
    high_priority_items = [item for item in state["priority_list"] if item["priority_rank"] <= 3]
    
    # 构建提案
    proposal = {
        "proposal_id": f"REFACTOR-{datetime.now().strftime('%Y%m%d')}",
        "generated_at": datetime.now().isoformat(),
        "summary": {
            "total_modules_scanned": len(state["scanned_modules"]),
            "critical_debt_count": len([i for i in state["debt_analysis"] if i["risk_level"] == "critical"]),
            "high_debt_count": len([i for i in state["debt_analysis"] if i["risk_level"] == "high"]),
            "recommended_immediate": len([i for i in state["debt_analysis"] if i["recommendation"] == "immediate_reconstruction"]),
        },
        "top_priority_modules": [
            {
                "module": item["module_name"],
                "debt_score": item["debt_score"],
                "estimated_days": item["estimated_fix_days"],
                "reasoning": item["reasoning"],
            }
            for item in high_priority_items
        ],
        "execution_plan": {
            "sprint_1": {
                "modules": [item["module_name"] for item in high_priority_items[:1]],
                "estimated_days": sum([item["estimated_fix_days"] for item in high_priority_items[:1]]),
                "risk_note": high_priority_items[0]["reasoning"][:2] if high_priority_items else []
            },
            "sprint_2": {
                "modules": [item["module_name"] for item in high_priority_items[1:2]],
                "estimated_days": sum([item["estimated_fix_days"] for item in high_priority_items[1:2]]),
            } if len(high_priority_items) > 1 else None,
            "sprint_3": {
                "modules": [item["module_name"] for item in high_priority_items[2:3]],
                "estimated_days": sum([item["estimated_fix_days"] for item in high_priority_items[2:3]]),
            } if len(high_priority_items) > 2 else None,
        },
        "total_estimated_effort_days": sum([item["estimated_fix_days"] for item in high_priority_items]),
        "recommendations": [
            f"立即启动 {high_priority_items[0]['module_name']} 的重构工作",
            f"在重构前为 {high_priority_items[0]['module_name']} 补充单元测试（当前覆盖率不足40%）",
            f"通知上游依赖团队（{len(high_priority_items[0].get('upstream_services', []))}个服务）变更窗口",
        ] if high_priority_items else [],
    }
    
    state["proposal"] = proposal
    state["current_step"] = "completed"
    
    print(f"   ✅ 提案生成完成")
    print(f"   📄 提案ID: {proposal['proposal_id']}")
    print(f"   🎯 建议立即处理: {proposal['recommendations'][0] if proposal['recommendations'] else '无'}")
    
    return state


def should_continue(state: AgentState) -> str:
    """决定是否继续执行"""
    if state["current_step"] == "completed":
        return "end"
    return "continue"


# ============================================================
# 第四部分：构建 LangGraph 工作流
# ============================================================

try:
    from langgraph.graph import StateGraph, END
    
    def build_workflow():
        """构建 Agent 工作流"""
        workflow = StateGraph(AgentState)
        
        # 添加节点
        workflow.add_node("scanner", scanner_agent)
        workflow.add_node("analyzer", analysis_agent)
        workflow.add_node("prioritizer", priority_agent)
        workflow.add_node("proposer", proposal_agent)
        
        # 设置入口点
        workflow.set_entry_point("scanner")
        
        # 添加边
        workflow.add_edge("scanner", "analyzer")
        workflow.add_edge("analyzer", "prioritizer")
        workflow.add_edge("prioritizer", "proposer")
        workflow.add_edge("proposer", END)
        
        return workflow.compile()
    
    USE_LANGGRAPH = True
    
except ImportError:
    print("⚠️ LangGraph 未安装，使用简化版流程\n")
    USE_LANGGRAPH = False


# ============================================================
# 第五部分：运行与输出
# ============================================================

def run_agent_without_langgraph():
    """不使用 LangGraph 的运行方式（备用）"""
    print("=" * 60)
    print("🤖 技术债务评估与重构 Agent 启动")
    print("=" * 60)
    
    # 初始化状态
    state: AgentState = {
        "modules": [module_to_dict(m) for m in MOCK_MODULES],
        "scanned_modules": [],
        "debt_analysis": [],
        "priority_list": [],
        "proposal": {},
        "current_step": "init",
        "errors": [],
    }
    
    # 顺序执行各 Agent
    state = scanner_agent(state)
    state = analysis_agent(state)
    state = priority_agent(state)
    state = proposal_agent(state)
    
    return state


def run_agent():
    """运行 Agent"""
    if USE_LANGGRAPH:
        try:
            workflow = build_workflow()
            initial_state: AgentState = {
                "modules": [module_to_dict(m) for m in MOCK_MODULES],
                "scanned_modules": [],
                "debt_analysis": [],
                "priority_list": [],
                "proposal": {},
                "current_step": "init",
                "errors": [],
            }
            final_state = workflow.invoke(initial_state)
            return final_state
        except Exception as e:
            print(f"❌ LangGraph 运行失败: {e}")
            return run_agent_without_langgraph()
    else:
        return run_agent_without_langgraph()


def print_proposal(proposal: Dict[str, Any]):
    """打印提案到控制台"""
    print("\n" + "=" * 60)
    print("📋 重构提案报告")
    print("=" * 60)
    print(f"提案编号: {proposal.get('proposal_id', 'N/A')}")
    print(f"生成时间: {proposal.get('generated_at', 'N/A')}")
    
    summary = proposal.get("summary", {})
    print(f"\n📊 扫描摘要:")
    print(f"   - 总扫描模块: {summary.get('total_modules_scanned', 0)}")
    print(f"   - Critical 债务: {summary.get('critical_debt_count', 0)}")
    print(f"   - High 债务: {summary.get('high_debt_count', 0)}")
    print(f"   - 建议立即重构: {summary.get('recommended_immediate', 0)}")
    
    print(f"\n🎯 Top 优先级模块:")
    for i, module in enumerate(proposal.get("top_priority_modules", [])):
        print(f"\n   {i+1}. {module['module']}")
        print(f"      债务得分: {module['debt_score']}")
        print(f"      预估工期: {module['estimated_days']} 人日")
        print(f"      推理依据:")
        for reason in module.get("reasoning", [])[:3]:
            print(f"        - {reason}")
    
    print(f"\n📅 执行计划:")
    plan = proposal.get("execution_plan", {})
    if plan.get("sprint_1"):
        print(f"   Sprint 1 ({plan['sprint_1'].get('estimated_days', 0)}人日): {plan['sprint_1'].get('modules', [])}")
    if plan.get("sprint_2"):
        print(f"   Sprint 2 ({plan['sprint_2'].get('estimated_days', 0)}人日): {plan['sprint_2'].get('modules', [])}")
    if plan.get("sprint_3"):
        print(f"   Sprint 3 ({plan['sprint_3'].get('estimated_days', 0)}人日): {plan['sprint_3'].get('modules', [])}")
    
    print(f"\n💡 建议:")
    for rec in proposal.get("recommendations", []):
        print(f"   - {rec}")
    
    print(f"\n📈 总计预估工时: {proposal.get('total_estimated_effort_days', 0)} 人日")


# ============================================================
# 第六部分：主函数
# ============================================================

if __name__ == "__main__":
    print("""
╔══════════════════════════════════════════════════════════════╗
║    技术债务优先级评估与重构提案 Agent                          ║
║    Technical Debt Assessment & Refactoring Agent             ║
╚══════════════════════════════════════════════════════════════╝
    """)
    
    # 运行 Agent
    final_state = run_agent()
    
    # 输出最终提案
    if final_state.get("proposal"):
        print_proposal(final_state["proposal"])
    else:
        print("\n❌ 未能生成提案，请检查错误")
        if final_state.get("errors"):
            for err in final_state["errors"]:
                print(f"   - {err}")
    
    print("\n" + "=" * 60)
    print("✅ Agent 执行完成")
    print("=" * 60)