import os
import datetime
from decimal import Decimal, getcontext

from flask import Blueprint, request, jsonify, send_file

from ..utils.db import DB
from ..common.decorators import auditor_required
from ..common.pdf_generator import generate_loan_contract
from ..utils.check_disc import check_discount_eligibility

# 创建蓝图
auditor_bp = Blueprint("auditor", __name__, url_prefix="/auditor")


# ==========================
# 功能1：查询客户征信报告
# ==========================
@auditor_bp.route("/credit-report/<int:customer_id>", methods=["GET"])
@auditor_required
def get_customer_credit_report(_current_auditor=None, customer_id=None, **kwargs):
    """
    查询客户征信报告
    - 包含：负债总额、历史贷款记录、信用卡记录
    """
    try:
        # 1. 查询客户基本信息
        customer = DB.fetch_one("""
            SELECT name, id_card, phone, annual_income 
            FROM customers 
            WHERE customer_id = %s
        """, (customer_id,))
        if not customer:
            return jsonify({"error": "客户不存在"}), 404

        # 2. 查询最新征信报告（取最新日期的报告）
        credit_report = DB.fetch_one("""
            SELECT report_id, total_debt, report_date 
            FROM credit_reports 
            WHERE customer_id = %s 
            ORDER BY report_date DESC LIMIT 1
        """, (customer_id,))
        if not credit_report:
            return jsonify({
                "message": "客户暂无征信报告",
                "customer_info": customer,
                "credit_report": None,
                "loan_history": [],
                "credit_cards": []
            }), 200

        # 3. 查询历史贷款记录
        loan_history = DB.fetch_all("""
            SELECT history_id, loan_date, loan_amount, settled_date, overdue_count 
            FROM loan_history 
            WHERE report_id = %s
        """, (credit_report['report_id'],))

        # 4. 查询信用卡记录
        credit_cards = DB.fetch_all("""
            SELECT card_id, bank_name, card_tail, currency, credit_limit, used_limit, is_overdue 
            FROM credit_cards 
            WHERE report_id = %s
        """, (credit_report['report_id'],))

        # 5. 格式化返回数据（Decimal转float，日期格式化）
        formatted_loan_history = []
        for history in loan_history:
            formatted_loan_history.append({
                "history_id": history['history_id'],
                "loan_date": history['loan_date'].strftime("%Y年%m月%d日") if history['loan_date'] else None,
                "loan_amount": float(history['loan_amount']) if history['loan_amount'] else 0.0,
                "settled_date": history['settled_date'].strftime("%Y年%m月%d日") if history['settled_date'] else None,
                "overdue_count": history['overdue_count'] if history['overdue_count'] else 0
            })

        formatted_credit_cards = []
        for card in credit_cards:
            formatted_credit_cards.append({
                "card_id": card['card_id'],
                "bank_name": card['bank_name'],
                "card_tail": card['card_tail'],
                "currency": card['currency'] or "人民币",
                "credit_limit": float(card['credit_limit']) if card['credit_limit'] else 0.0,
                "used_limit": float(card['used_limit']) if card['used_limit'] else 0.0,
                "is_overdue": card['is_overdue'],
                "overdue_status": "逾期" if card['is_overdue'] else "正常"
            })

        return jsonify({
            "customer_info": {
                "customer_id": customer_id,
                "name": customer['name'],
                "id_card": customer['id_card'],
                "phone": customer['phone'],
                "annual_income": float(customer['annual_income']) if customer['annual_income'] else 0.0
            },
            "credit_report": {
                "report_id": credit_report['report_id'],
                "total_debt": float(credit_report['total_debt']),
                "report_date": credit_report['report_date'].strftime("%Y年%m月%d日")
            },
            "loan_history": formatted_loan_history,
            "credit_cards": formatted_credit_cards
        }), 200

    except Exception as e:
        print(f"查询征信报告失败：{str(e)}")
        return jsonify({"error": f"服务器错误：{str(e)}"}), 500


# ==========================
# 功能2：查询待审核的贷款申请列表
# ==========================
@auditor_bp.route("/loan-applications/pending", methods=["GET"])
@auditor_required
def get_pending_loan_applications(_current_auditor=None, **kwargs):
    """
    查询所有待审核的贷款申请（状态为Pending）
    """
    try:
        # 查询待审核申请列表
        pending_applications = DB.fetch_all("""
            SELECT la.application_id, la.customer_id, c.name as customer_name,
                   lp.project_name, la.applied_amount, la.applied_term_months,
                   la.preview_rate, la.application_date
            FROM loan_applications la
            LEFT JOIN customers c ON la.customer_id = c.customer_id
            LEFT JOIN loan_projects lp ON la.project_id = lp.project_id
            WHERE la.status = 'Pending'
            ORDER BY la.application_date DESC
        """)

        # 格式化数据
        formatted_applications = []
        for app in pending_applications:
            formatted_applications.append({
                "application_id": app['application_id'],
                "customer_id": app['customer_id'],
                "customer_name": app['customer_name'],
                "project_name": app['project_name'],
                "applied_amount": float(app['applied_amount']),
                "applied_term_months": app['applied_term_months'],
                "preview_rate": float(app['preview_rate']) if app['preview_rate'] else 0.0,
                "application_date": app['application_date'].strftime("%Y年%m月%d日 %H:%M")
            })

        return jsonify({
            "total_count": len(formatted_applications),
            "pending_applications": formatted_applications
        }), 200

    except Exception as e:
        print(f"查询待审核申请失败：{str(e)}")
        return jsonify({"error": f"服务器错误：{str(e)}"}), 500


# ==========================
# 功能3：审核贷款申请
# ==========================
@auditor_bp.route("/loan-applications/<int:application_id>/approve", methods=["POST"])
@auditor_required
def approve_loan_application(_current_auditor=None, application_id=None, **kwargs):
    """
    审核贷款申请
    JSON：
    {
      "approval_result": "Approved",  // Approved/Rejected
      "approved_amount": 200000.00,   // 仅Approved时必填，需在项目金额区间内
      "approved_term_months": 36,     // 仅Approved时必填，需在项目期限区间内
      "approved_rate": 0.04,        // 仅Approved时必填，需在项目利率区间内
      "policy_id": 1
    }
    """
    try:
        # 1. 获取请求参数
        data = request.get_json()
        approval_result = data.get("approval_result", "").capitalize()
        policy_id = data.get("policy_id")
        auditor_id = _current_auditor["auditor_id"]

        # 2. 基础参数校验
        if approval_result not in ["Approved", "Rejected"]:
            return jsonify({"error": "审核结果仅支持 Approved/Rejected"}), 400

        # 3. 查询贷款申请关联信息
        application = DB.fetch_one("""
            SELECT la.*, lp.min_amount, lp.max_amount, lp.min_term_months, 
                   lp.max_term_months, lp.min_annual_rate, lp.max_annual_rate,
                   lp.project_name, lp.repayment_method, lp.overdue_rate,
                   c.customer_id, c.name as customer_name, c.id_card, c.phone
            FROM loan_applications la
            LEFT JOIN loan_projects lp ON la.project_id = lp.project_id
            LEFT JOIN customers c ON la.customer_id = c.customer_id
            WHERE la.application_id = %s
        """, (application_id,))

        if not application:
            return jsonify({"error": "贷款申请不存在"}), 404
        if application['status'] != 'Pending':
            return jsonify({"error": f"该申请当前状态为{application['status']}，无法审核"}), 400

        # 4. 初始化优惠信息
        discount_info = {
            "policy_id": None,
            "discount_rate": 0.0,
            "original_rate": None,
            "final_rate": None
        }

        # 5. 处理审核通过逻辑
        approved_amount = None
        approved_term_months = None
        approved_rate = None
        if approval_result == "Approved":
            approved_amount = Decimal(str(data.get("approved_amount", 0)))
            approved_term_months = data.get("approved_term_months")
            approved_rate = Decimal(str(data.get("approved_rate", 0)))

            # 基础参数校验
            if not approved_amount or not approved_term_months or not approved_rate:
                return jsonify({"error": "审核通过时，金额、期限、利率为必填项"}), 400
            if not (application['min_amount'] <= approved_amount <= application['max_amount']):
                return jsonify({
                                   "error": f"审批金额需在{float(application['min_amount'])}-{float(application['max_amount'])}元区间内"}), 400
            if not (application['min_term_months'] <= approved_term_months <= application['max_term_months']):
                return jsonify({
                                   "error": f"审批期限需在{application['min_term_months']}-{application['max_term_months']}个月区间内"}), 400
            if not (application['min_annual_rate'] <= approved_rate <= application['max_annual_rate']):
                return jsonify({
                                   "error": f"审批利率需在{float(application['min_annual_rate']) * 100:.4f}%-{float(application['max_annual_rate']) * 100:.4f}%区间内"}), 400
            if approved_term_months not in [3, 6, 12, 24, 36, 48, 60]:
                return jsonify({"error": "审批期限仅支持 3/6/12/24/36/48/60 个月"}), 400

            # 5.1 优惠条件校验
            discount_info["original_rate"] = float(approved_rate)
            if policy_id:
                is_eligible, discount_result = check_discount_eligibility(application['customer_id'], policy_id)
                if not is_eligible:
                    return jsonify({"error": f"优惠条件校验失败：{discount_result}"}), 400
                discount_rate = Decimal(str(discount_result))
                final_rate = approved_rate * (Decimal('1') - discount_rate)
                discount_info.update({
                    "policy_id": policy_id,
                    "discount_rate": float(discount_rate),
                    "final_rate": float(final_rate)
                })
            else:
                discount_info["final_rate"] = float(approved_rate)

        # 6. 开启数据库事务
        DB.execute("START TRANSACTION")

        try:
            # 6.1 写入审核记录
            insert_approval_sql = """
                INSERT INTO approval_records (
                    application_id, auditor_id, approval_time, approval_result,
                    approved_amount, approved_term_months, approved_rate
                ) VALUES (%s, %s, NOW(), %s, %s, %s, %s)
            """
            DB.execute(insert_approval_sql, (
                application_id,
                auditor_id,
                approval_result,
                approved_amount if approval_result == "Approved" else None,
                approved_term_months if approval_result == "Approved" else None,
                approved_rate if approval_result == "Approved" else None
            ))

            # 6.2 更新申请状态
            update_application_sql = "UPDATE loan_applications SET status = %s WHERE application_id = %s"
            DB.execute(update_application_sql, (approval_result, application_id))

            # 6.3 生成合同+存储优惠信息（优惠信息写入loan_contracts）
            contract_path = None
            if approval_result == "Approved":
                # 组装合同生成参数
                application_info = {
                    "application_id": application_id,
                    "applied_amount": application['applied_amount'],
                    "applied_term_months": application['applied_term_months']
                }
                approval_info = {
                    "approved_amount": approved_amount,
                    "approved_term_months": approved_term_months,
                    "approved_rate": approved_rate
                }
                customer_info = {
                    "name": application['customer_name'],
                    "id_card": application['id_card'],
                    "phone": application['phone']
                }
                loan_project_info = {
                    "project_name": application['project_name'],
                    "repayment_method": application['repayment_method'],
                    "overdue_rate": application['overdue_rate']
                }

                # 生成PDF合同（传入优惠信息）
                contract_path = generate_loan_contract(
                    application_info, approval_info, customer_info, loan_project_info,
                    auditor_id, discount_info
                )

                # ========== 插入合同时直接写入优惠信息 ==========
                insert_contract_sql = """
                    INSERT INTO loan_contracts (
                        application_id, contract_path, contract_status,
                        policy_id, discount_rate, original_annual_rate, final_annual_rate
                    ) VALUES (%s, %s, 'Generated', %s, %s, %s, %s)
                """
                DB.execute(insert_contract_sql, (
                    application_id,
                    contract_path,
                    discount_info['policy_id'],  # 优惠政策ID
                    discount_info['discount_rate'],  # 折扣率
                    discount_info['original_rate'],  # 优惠前利率
                    discount_info['final_rate']  # 优惠后利率
                ))

            # 提交事务
            DB.execute("COMMIT")

        except Exception as txn_e:
            DB.execute("ROLLBACK")
            raise txn_e

        # 7. 构造返回结果
        result = {
            "message": f"贷款申请{approval_result}成功",
            "application_id": application_id,
            "approval_result": approval_result,
            "auditor_id": auditor_id,
            "approval_time": datetime.datetime.now().strftime("%Y年%m月%d日 %H:%M:%S")
        }

        if approval_result == "Approved":
            result["approval_details"] = {
                "approved_amount": float(approved_amount),
                "approved_term_months": approved_term_months,
                "approved_rate": float(approved_rate),
                "contract_path": contract_path,
                "contract_download_url": f"/auditor/loan-contracts/{os.path.basename(contract_path)}" if contract_path else None
            }
            if discount_info['discount_rate'] > 0:
                result["approval_details"]["discount_info"] = {
                    "policy_id": discount_info['policy_id'],
                    "discount_rate": discount_info['discount_rate'],
                    "original_annual_rate": discount_info['original_rate'],
                    "final_annual_rate": discount_info['final_rate'],
                    "discount_desc": f"利率减免{discount_info['discount_rate'] * 100:.4f}%"
                }

        return jsonify(result), 200

    except Exception as e:
        try:
            DB.execute("ROLLBACK")
        except:
            pass
        print(f"审核贷款申请失败：{str(e)}")
        return jsonify({"error": f"服务器错误：{str(e)}"}), 500


# ==========================
# 功能4：下载贷款合同PDF
# ==========================
@auditor_bp.route("/loan-contracts/<filename>", methods=["GET"])
@auditor_required
def download_loan_contract(filename, **kwargs):
    """
    下载生成的贷款合同PDF
    """
    try:
        contract_path = os.path.join("./loan_contracts", filename)
        if not os.path.exists(contract_path):
            return jsonify({"error": "合同文件不存在"}), 404

        # 返回文件下载响应
        return send_file(
            contract_path,
            as_attachment=True,
            download_name=f"贷款合同_{filename}",
            mimetype="application/pdf"
        )

    except Exception as e:
        print(f"下载合同失败：{str(e)}")
        return jsonify({"error": f"服务器错误：{str(e)}"}), 500
