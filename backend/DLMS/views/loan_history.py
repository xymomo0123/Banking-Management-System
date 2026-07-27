from datetime import date
from decimal import Decimal
from ..utils.db import DB
from ..utils.credit_card_task import refresh_customer_debt


def add_loan_history(loan_id):
    """
    贷款发放时添加历史记录
    :param loan_id: 贷款ID
    :return: dict - 结构化返回结果
             {
                 "code": 200/404/500,
                 "message": "提示信息",
                 "data": None/{"customer_id": xxx},
                 "error": None/异常信息
             }
    """
    try:
        # 获取贷款基础信息
        loan = DB.fetch_one("""
            SELECT l.loan_amount, l.loan_date, l.customer_id, cr.report_id
            FROM loans l
            LEFT JOIN credit_reports cr ON l.customer_id = cr.customer_id
            WHERE l.loan_id = %s
        """, (loan_id,))
        if not loan:
            return {
                "code": 404,
                "message": f"贷款{loan_id}不存在，无法添加历史记录",
                "data": None,
                "error": None
            }

        # 添加贷款历史
        DB.execute("""
            INSERT INTO loan_history (
                report_id, loan_date, loan_amount, settled_date, overdue_count
            ) VALUES (%s, %s, %s, NULL, 0)
        """, (
            loan["report_id"],
            loan["loan_date"] or date.today(),
            loan["loan_amount"]
        ))

        # 刷新客户负债
        refresh_customer_debt(loan["customer_id"])

        return {
            "code": 200,
            "message": f"贷款{loan_id}已添加历史记录，客户{loan['customer_id']}负债已刷新",
            "data": {"customer_id": loan["customer_id"], "loan_id": loan_id},
            "error": None
        }

    except Exception as e:
        # 捕获异常并返回结构化错误信息
        error_msg = f"添加贷款{loan_id}历史记录失败：{str(e)}"
        return {
            "code": 500,
            "message": error_msg,
            "data": None,
            "error": str(e)
        }


def update_loan_history_settled(loan_id):
    """
    贷款结清时更新历史记录
    :param loan_id: 贷款ID
    :return: dict - 结构化返回结果
    """
    try:
        # 获取贷款信息
        loan = DB.fetch_one("""
            SELECT l.settled_at, l.customer_id, lh.history_id
            FROM loans l
            LEFT JOIN credit_reports cr ON l.customer_id = cr.customer_id
            LEFT JOIN loan_history lh ON cr.report_id = lh.report_id
            WHERE l.loan_id = %s AND lh.settled_date IS NULL
        """, (loan_id,))
        if not loan:
            return {
                "code": 404,
                "message": f"贷款{loan_id}无未结清历史记录",
                "data": None,
                "error": None
            }

        # 更新结清日期
        DB.execute("""
            UPDATE loan_history 
            SET settled_date = %s 
            WHERE history_id = %s
        """, (loan["settled_at"].date(), loan["history_id"]))

        # 刷新客户负债
        refresh_customer_debt(loan["customer_id"])

        return {
            "code": 200,
            "message": f"贷款{loan_id}已结清，历史记录更新完成",
            "data": {"customer_id": loan["customer_id"], "loan_id": loan_id, "history_id": loan["history_id"]},
            "error": None
        }

    except Exception as e:
        error_msg = f"更新贷款{loan_id}结清记录失败：{str(e)}"
        return {
            "code": 500,
            "message": error_msg,
            "data": None,
            "error": str(e)
        }


def update_loan_overdue_count(loan_id):
    """
    贷款逾期时更新逾期次数
    :param loan_id: 贷款ID
    :return: dict - 结构化返回结果
    """
    try:
        # 获取贷款历史记录ID
        history_id = DB.fetch_one("""
            SELECT lh.history_id, l.customer_id
            FROM loans l
            LEFT JOIN credit_reports cr ON l.customer_id = cr.customer_id
            LEFT JOIN loan_history lh ON cr.report_id = lh.report_id
            WHERE l.loan_id = %s AND lh.settled_date IS NULL
        """, (loan_id,))
        if not history_id:
            return {
                "code": 404,
                "message": f"贷款{loan_id}无未结清历史记录，无法更新逾期次数",
                "data": None,
                "error": None
            }

        # 逾期次数+1
        DB.execute("""
            UPDATE loan_history 
            SET overdue_count = overdue_count + 1 
            WHERE history_id = %s
        """, (history_id["history_id"],))

        return {
            "code": 200,
            "message": f"贷款{loan_id}逾期次数+1",
            "data": {"loan_id": loan_id, "history_id": history_id["history_id"],
                     "customer_id": history_id["customer_id"]},
            "error": None
        }

    except Exception as e:
        error_msg = f"更新贷款{loan_id}逾期次数失败：{str(e)}"
        return {
            "code": 500,
            "message": error_msg,
            "data": None,
            "error": str(e)
        }
