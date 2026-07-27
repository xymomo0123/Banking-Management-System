from flask import Blueprint, request, jsonify
from decimal import Decimal
from datetime import datetime, date

from ..utils.db import DB
from ..common.decorators import clerk_required

clerk_bp = Blueprint("clerk", __name__, url_prefix="/clerk")


# -------------------------- 功能1：筛选目标客户 --------------------------
@clerk_bp.route("/customers/filter", methods=["POST"])
@clerk_required
def filter_customers(_current_clerk=None, **kwargs):
    """
    组合条件筛选目标客户
    请求JSON：
    {
      "gender": "男",               // 可选：男/女
      "birth_start": "1980-01-01", // 可选：出生日期起始
      "birth_end": "1990-12-31",   // 可选：出生日期结束
      "occupation": "企业高管",    // 可选：职业
      "title": "高级工程师",       // 可选：职称
      "income_min": 200000,       // 可选：年收入下限（元）
      "income_max": 500000,       // 可选：年收入上限（元）
      "work_years_min": 5,        // 可选：就职年限下限（年）
      "work_years_max": 10,       // 可选：就职年限上限（年）
      "marital_status": "已婚"    // 可选：未婚/已婚/离异/丧偶
    }
    """
    try:
        data = request.get_json()
        if not data:
            return jsonify({"error": "请求体不能为空"}), 400

        # 构建筛选条件和参数
        conditions = []
        params = []

        # 性别筛选
        if data.get("gender"):
            conditions.append("c.gender = %s")
            params.append(data["gender"])

        # 出生日期范围
        if data.get("birth_start"):
            conditions.append("c.birth_date >= %s")
            params.append(data["birth_start"])
        if data.get("birth_end"):
            conditions.append("c.birth_date <= %s")
            params.append(data["birth_end"])

        # 职业
        if data.get("occupation"):
            conditions.append("c.occupation = %s")
            params.append(data["occupation"])

        # 职称
        if data.get("title"):
            conditions.append("c.title = %s")
            params.append(data["title"])

        # 年收入范围
        if data.get("income_min"):
            conditions.append("c.annual_income >= %s")
            params.append(Decimal(str(data["income_min"])))
        if data.get("income_max"):
            conditions.append("c.annual_income <= %s")
            params.append(Decimal(str(data["income_max"])))

        # 就职年限范围
        if data.get("work_years_min"):
            conditions.append("c.employment_years >= %s")
            params.append(int(data["work_years_min"]))
        if data.get("work_years_max"):
            conditions.append("c.employment_years <= %s")
            params.append(int(data["work_years_max"]))

        # 婚姻状况
        if data.get("marital_status"):
            conditions.append("c.marital_status = %s")
            params.append(data["marital_status"])

        # 构建SQL
        base_sql = """
            SELECT c.customer_id, c.name, c.gender, c.birth_date, c.occupation,
                   c.title, c.annual_income, c.employment_years, c.marital_status,
                   c.phone
            FROM customers c
        """
        if conditions:
            base_sql += " WHERE " + " AND ".join(conditions)
        base_sql += " ORDER BY c.annual_income DESC"

        # 执行查询并格式化结果
        customers = DB.fetch_all(base_sql, tuple(params))
        formatted_customers = []
        for cust in customers:
            formatted_customers.append({
                "customer_id": cust["customer_id"],
                "name": cust["name"],
                "gender": cust["gender"],
                "birth_date": cust["birth_date"],
                "occupation": cust["occupation"],
                "title": cust["title"],
                "annual_income": float(cust["annual_income"]) if cust["annual_income"] else 0,
                "work_years": cust["employment_years"],
                "marital_status": cust["marital_status"],
                "phone": cust["phone"]
            })

        return jsonify({
            "total": len(formatted_customers),
            "customers": formatted_customers
        }), 200

    except Exception as e:
        print(f"筛选客户失败: {e}")
        return jsonify({"error": f"服务器错误：{str(e)}"}), 500


# -------------------------- 功能2：推荐贷款项目 --------------------------
@clerk_bp.route("/customers/<int:cust_id>/recommend", methods=["POST"])
@clerk_required
def recommend_loan(_current_clerk=None, cust_id=None, **kwargs):
    """
    向指定客户推荐贷款项目
    请求JSON：
    {
      "project_ids": [1, 2],  // 推荐的贷款项目ID列表，不能直接给整数，否则len()报错
    }
    """
    try:
        # 校验参数
        data = request.get_json()
        if not data or not data.get("project_ids"):
            return jsonify({"error": "请选择要推荐的贷款项目"}), 400

        project_ids = data.get("project_ids")
        clerk_id = _current_clerk["clerk_id"]

        # 校验客户和项目是否存在
        # 校验客户
        cust = DB.fetch_one("SELECT customer_id FROM customers WHERE customer_id = %s", (cust_id,))
        if not cust:
            return jsonify({"error": "客户不存在"}), 404

        # 校验项目（仅推荐 active 的项目）
        valid_projects = DB.fetch_all("""
            SELECT project_id FROM loan_projects WHERE project_id IN (%s) AND active = 1
        """ % ",".join(["%s"] * len(project_ids)), tuple(project_ids))
        valid_project_ids = [p["project_id"] for p in valid_projects]
        if not valid_project_ids:
            return jsonify({"error": "无有效可推荐的贷款项目"}), 400

        # 写入推荐表（营业员本次推荐会覆盖对该客户的历史推荐）
        DB.execute("DELETE FROM recommendations WHERE customer_id = %s", (cust_id,))

        # 批量插入推荐记录
        insert_sql = """
            INSERT INTO recommendations (customer_id, project_id, clerk_id)
            VALUES (%s, %s, %s)
        """
        for pid in valid_project_ids:
            DB.execute(insert_sql, (cust_id, pid, clerk_id,))

        # 查询推荐的项目详情返回
        recommended_projects = DB.fetch_all("""
            SELECT p.project_id, p.project_name, p.min_amount, p.max_amount,
                   p.min_term_months, p.max_term_months, p.min_annual_rate
            FROM loan_projects p
            WHERE p.project_id IN (%s)
        """ % ",".join(["%s"] * len(valid_project_ids)), tuple(valid_project_ids))

        formatted_projects = []
        for proj in recommended_projects:
            formatted_projects.append({
                "project_id": proj["project_id"],
                "project_name": proj["project_name"],
                "min_amount": float(proj["min_amount"]),
                "max_amount": float(proj["max_amount"]),
                "min_term_months": proj["min_term_months"],
                "max_term_months": proj["max_term_months"],
                "min_annual_rate": float(proj["min_annual_rate"])
            })

        return jsonify({
            "message": f"成功向客户{cust_id}推荐{len(formatted_projects)}个贷款项目",
            "recommended_projects": formatted_projects
        }), 200

    except Exception as e:
        print(f"推荐贷款项目失败: {e}")
        return jsonify({"error": f"服务器错误：{str(e)}"}), 500


# -------------------------- 功能3：跟进逾期还款 --------------------------
@clerk_bp.route("/overdue/alerts", methods=["GET"])
@clerk_required
def get_overdue_alerts(_current_clerk=None, **kwargs):
    """
    查看逾期还款报警列表
    可选参数：
      days: 逾期天数（如?days=7，查询逾期7天以上的）
    """
    try:
        overdue_days = request.args.get("days", 0, type=int)

        sql = """
            SELECT 
                l.loan_id,
                c.customer_id, c.name, c.phone,
                rp.term,
                rp.due_date,
                rp.total_due,
                DATEDIFF(CURDATE(), rp.due_date) AS overdue_days, 
                rp.total_due
                    * (1 + l.overdue_rate * DATEDIFF(CURDATE(), rp.due_date))
                    AS overdue_amount,
                l.annual_rate,
                l.overdue_rate
            FROM repayment_plans rp
            LEFT JOIN loans l ON rp.loan_id = l.loan_id
            LEFT JOIN customers c ON l.customer_id = c.customer_id
            WHERE rp.status = 'Overdue'  # 状态为逾期
              AND rp.due_date < CURDATE()  # 还款日已过
        """

        params = []

        # 可选：筛选逾期天数
        if overdue_days > 0:
            sql += " AND DATEDIFF(CURDATE(), rp.due_date) >= %s"
            params.append(overdue_days)

        sql += " ORDER BY overdue_days DESC"

        overdue_alerts = DB.fetch_all(sql, tuple(params))

        # 格式化返回
        formatted_alerts = []
        for alert in overdue_alerts:
            formatted_alerts.append({
                "loan_id": alert["loan_id"],
                "customer": {
                    "id": alert["customer_id"],
                    "name": alert["name"],
                    "phone": alert["phone"]
                },
                "repayment": {
                    "term": alert["term"],
                    "due_date": alert["due_date"].strftime("%Y-%m-%d"),
                    "should_pay": float(alert["total_due"]),
                    "overdue_days": alert["overdue_days"],
                    "overdue_amount": float(alert["overdue_amount"])
                },
                "loan_info": {
                    "annual_rate": float(alert["annual_rate"]),
                    "overdue_rate": float(alert["overdue_rate"])
                }
            })

        return jsonify({
            "total": len(formatted_alerts),
            "overdue_alerts": formatted_alerts
        }), 200

    except Exception as e:
        print(f"查询逾期报警失败: {e}")
        return jsonify({"error": f"服务器错误：{str(e)}"}), 500


@clerk_bp.route("/overdue/<int:loan_id>/follow", methods=["POST"])
@clerk_required
def follow_overdue(_current_clerk=None, loan_id=None, **kwargs):
    """
    跟进逾期客户（记录跟进日志）
    请求JSON：
    {
      "follow_content": "已联系客户，客户承诺3日内还款",  // 跟进内容
      "follow_result": "承诺还款"  // 跟进结果：未接通/承诺还款/拒绝还款/其他
    }
    """
    try:
        # 1. 校验参数
        data = request.get_json()
        if not data or not data.get("follow_content"):
            return jsonify({"error": "请填写跟进内容"}), 400

        follow_content = data["follow_content"]
        follow_result = data.get("follow_result", "其他")
        clerk_id = _current_clerk["clerk_id"]

        # 2. 校验贷款是否存在且逾期
        loan = DB.fetch_one("""
            SELECT l.loan_id, c.customer_id, c.name
            FROM loans l
            LEFT JOIN customers c ON l.customer_id = c.customer_id
            WHERE l.loan_id = %s
        """, (loan_id,))
        if not loan:
            return jsonify({"error": "贷款记录不存在"}), 404

        # 3. 写入跟进日志
        insert_sql = """
            INSERT INTO follow_records (
                loan_id, customer_id, clerk_id, follow_content, 
                follow_result, follow_time
            ) VALUES (%s, %s, %s, %s, %s, NOW())
        """
        DB.execute(insert_sql, (
            loan_id,
            loan["customer_id"],
            clerk_id,
            follow_content,
            follow_result
        ))

        return jsonify({
            "message": f"成功记录对贷款{loan_id}（客户{loan['name']}）的跟进日志",
            "follow_info": {
                "loan_id": loan_id,
                "customer_name": loan["name"],
                "clerk_id": clerk_id,
                "follow_time": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                "follow_result": follow_result
            }
        }), 200

    except Exception as e:
        print(f"跟进逾期客户失败: {e}")
        return jsonify({"error": f"服务器错误：{str(e)}"}), 500
