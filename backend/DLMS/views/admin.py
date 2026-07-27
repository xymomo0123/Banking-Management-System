import json
from flask import Blueprint, request, jsonify

from ..utils.db import DB
from ..common.decorators import admin_required

admin_bp = Blueprint("admin", __name__)

"""
# 1. 管理贷款项目（CRUD）
    - 增加贷款项目（如项目名称、额度、期限、利率等）
    - 查看所有贷款项目（active:false时，查看下架的项目）
    - 修改贷款项目（调整利率区间、是否启用）
    - 删除贷款项目（逻辑删除）

# 2. 设置贷款优惠（针对不同人群）
    - 新增优惠策略（项目ID、折扣率、生效日期）
    - 为优惠策略添加条件（如职业=教师、年收入>=100000）
    - 查看当前所有优惠策略及其条件
    - 修改 / 删除 优惠策略或条件

# 3. 查看贷款申请记录
    - 查看所有申请（包含客户信息、申请金额、期限、状态）
    - 可筛选（按日期、状态、贷款项目）
    - 查看单个申请详情（含客户 + 审核员 + 批准记录）
"""


# ========== 管理贷款项目 ==========
@admin_bp.route("/projects", methods=['GET'])
@admin_required
def list_projects():
    """
    获取贷款项目列表
    支持可选参数:
      active=true / false / all (默认: true)
    """
    active_param = request.args.get("active", "ture").lower()  # default: true

    try:
        if active_param == "true":
            sql = "SELECT * FROM loan_projects WHERE active = TRUE ORDER BY created_at DESC"
            projects = DB.fetch_all(sql)
        elif active_param == "false":
            sql = "SELECT * FROM loan_projects WHERE active = FALSE ORDER BY created_at DESC"
            projects = DB.fetch_all(sql)
        else:
            sql = "SELECT * FROM loan_projects ORDER BY created_at DESC"
            projects = DB.fetch_all(sql)

        return jsonify({"projects": projects}), 200

    except Exception as e:
        print(f"查询 loan_projects 出错: {e}")
        return jsonify({"error": "无法读取贷款项目数据"}), 500


@admin_bp.route("/projects/create", methods=["POST"])
@admin_required
def create_proj():
    data = request.get_json()
    required_fields = [
        "project_name", "repayment_method",
        "min_amount", "max_amount",
        "min_term_months", "max_term_months",
        "min_annual_rate", "max_annual_rate",
        "overdue_rate"
    ]

    missing = [f for f in required_fields if f not in data]
    if missing:
        return jsonify({
            "error": f"缺少字段: {', '.join(missing)}"
        }), 400

    values = [data[f] for f in required_fields]
    sql = """
        INSERT INTO loan_projects (
            project_name, repayment_method,
            min_amount, max_amount,
            min_term_months, max_term_months,
            min_annual_rate, max_annual_rate,
            overdue_rate
        ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
    """

    try:
        DB.execute(sql, tuple(values))
        return jsonify({"message": "贷款项目创建成功"}), 201

    except Exception as e:
        print("贷款项目创建失败:", e)
        return jsonify({"error": f"数据库错误：{e}"}), 500


@admin_bp.route("/projects/update", methods=['POST'])
@admin_required
def update_proj():
    try:  # 接收前端传来的项目ID
        data = request.get_json()
        project_id = data.get("project_id")

        if not project_id:
            return jsonify({"error": "缺少项目ID"}), 400

        sql = """
            UPDATE loan_projects
            SET project_name=%s,
                repayment_method=%s,
                min_amount=%s,
                max_amount=%s,
                min_term_months=%s,
                max_term_months=%s,
                min_annual_rate=%s,
                max_annual_rate=%s,
                overdue_rate=%s,
                active=%s
            WHERE project_id=%s
        """
        params = (
            data["project_name"],
            data["repayment_method"],
            data["min_amount"],
            data["max_amount"],
            data["min_term_months"],
            data["max_term_months"],
            data["min_annual_rate"],
            data["max_annual_rate"],
            data["overdue_rate"],
            data["active"],
            project_id
        )

        rows = DB.execute(sql, params, return_lastid=False)
        if rows == 0:  # 匹配了0行
            return jsonify({"error": "未找到项目"}), 404

        return jsonify({"message": "项目更新成功"}), 200

    except Exception as e:
        print(f"更新贷款项目失败: {e}")
        return jsonify({"error": "服务器错误"}), 500


@admin_bp.route("/projects/delete", methods=["POST"])
@admin_required
def delete_proj():
    try:
        data = request.get_json()
        project_id = data.get("project_id")

        if not project_id:
            return jsonify({"error": "缺少项目ID"}), 400

        # 不真正删除，标记 active = false
        sql = "UPDATE loan_projects SET active = FALSE WHERE project_id = %s"
        rows = DB.execute(sql, (project_id,), return_lastid=False)

        if rows == 0:
            return jsonify({"error": "项目不存在"}), 404

        return jsonify({"message": "项目已下架（逻辑删除）"}), 200

    except Exception as e:
        print(f"删除贷款项目失败: {e}")
        return jsonify({"error": "服务器错误"}), 500


# ========== 设置贷款优惠 ==========

@admin_bp.route("/discounts/create", methods=["POST"])
@admin_required
def create_discount():
    """创建优惠策略"""
    try:
        data = request.get_json()
        sql = """
            INSERT INTO discount_policies (project_id, discount_rate, start_date, end_date)
            VALUES (%s, %s, %s, %s)
        """
        params = (
            data["project_id"],
            data["discount_rate"],
            data["start_date"],
            data["end_date"],
        )
        discount_id = DB.execute(sql, params, return_lastid=True)  # 插入
        return jsonify({"message": "优惠策略创建成功", "discount_id": discount_id}), 201
    except Exception as e:
        print(f"新增优惠策略失败: {e}")
        return jsonify({"error": "服务器错误"}), 500


@admin_bp.route("/discounts/conditions/add", methods=["POST"])
@admin_required
def add_discount_condition():
    """为优惠策略添加条件"""
    try:
        data = request.get_json()
        sql = """
            INSERT INTO discount_conditions (policy_id, field_name, operator, condition_value)
            VALUES (%s, %s, %s, %s)
        """
        params = (data["policy_id"], data["field_name"], data["operator"], data["condition_value"])
        DB.execute(sql, params)
        return jsonify({"message": "优惠条件添加成功"}), 201
    except Exception as e:
        print(f"新增优惠条件失败: {e}")
        return jsonify({"error": "服务器错误"}), 500


@admin_bp.route("/discounts", methods=["GET"])
@admin_required
def list_discounts():
    """查看所有优惠策略及条件"""
    try:
        sql = "SELECT * FROM discount_policies ORDER BY start_date DESC"
        discounts = DB.fetch_all(sql)

        # 查询每个策略的条件
        for d in discounts:
            cond_sql = "SELECT field_name, operator, condition_value FROM discount_conditions WHERE policy_id = %s"
            d["conditions"] = DB.fetch_all(cond_sql, (d["policy_id"],))

        return jsonify({"discounts": discounts}), 200
    except Exception as e:
        print(f"查询优惠策略失败: {e}")
        return jsonify({"error": "服务器错误"}), 500


@admin_bp.route("/discounts/delete", methods=["POST"])
@admin_required
def delete_discount():
    """删除优惠策略"""
    try:
        data = request.get_json()
        discount_id = data.get("policy_id")
        DB.execute("DELETE FROM discount_policies WHERE policy_id = %s", (discount_id,))
        DB.execute("DELETE FROM discount_conditions WHERE policy_id = %s", (discount_id,))
        return jsonify({"message": "优惠策略删除成功"}), 200
    except Exception as e:
        print(f"删除优惠策略失败: {e}")
        return jsonify({"error": "服务器错误"}), 500


# ========== 查看贷款申请记录 ==========

@admin_bp.route("/applications", methods=["GET"])
@admin_required
def list_applications():
    """
    查看贷款申请记录（可筛选）
    支持参数：
      status=pending/accepted/cancelled
      project_id=数字
      date_from=yyyy-mm-dd
      date_to=yyyy-mm-dd
    """
    try:
        status = request.args.get("status")
        project_id = request.args.get("project_id")
        date_from = request.args.get("date_from")
        date_to = request.args.get("date_to")

        conditions = []
        params = []

        if status:
            conditions.append("status = %s")
            params.append(status)

        if project_id:
            conditions.append("project_id = %s")
            params.append(project_id)

        if date_from:
            conditions.append("created_at >= %s")
            params.append(date_from)

        if date_to:
            conditions.append("created_at <= %s")
            params.append(date_to)

        base_sql = "SELECT * FROM loan_applications"
        if conditions:
            base_sql += " WHERE " + " AND ".join(conditions)

        base_sql += " ORDER BY created_at DESC"

        applications = DB.fetch_all(base_sql, tuple(params))
        return jsonify({"applications": applications}), 200

    except Exception as e:
        print(f"查询贷款申请失败: {e}")
        return jsonify({"error": "服务器错误"}), 500
