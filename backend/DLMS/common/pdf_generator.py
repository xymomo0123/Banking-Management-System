import os
import datetime
from decimal import Decimal, getcontext
from reportlab.lib.pagesizes import A4
from reportlab.platypus import SimpleDocTemplate, Paragraph, Table, TableStyle, Spacer
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib import colors
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont

# 全局配置
getcontext().prec = 8
# 注册中文字体
pdfmetrics.registerFont(TTFont('SimSun', './Songti.ttc'))
# PDF存储根路径
CONTRACT_BASE_DIR = "./loan_contracts"

def _build_contract_content(
        application_info, approval_info, customer_info, loan_project_info,
        auditor_id, discount_info=None, is_signed=False, sign_time=None, customer_sign_name=None
):
    """
    构建合同PDF内容（新增优惠信息展示）
    """
    styles = getSampleStyleSheet()
    elements = []
    current_time = sign_time or datetime.datetime.now()
    # 默认无优惠
    discount_info = discount_info or {
        "discount_rate": 0.0,
        "original_rate": approval_info['approved_rate'],
        "final_rate": approval_info['approved_rate']
    }

    # 1. 合同标题（原有逻辑）
    title_text = "根号三机构贷款合同" + ("（已签署）" if is_signed else "")
    title_style = ParagraphStyle(
        'CustomTitle', parent=styles['Heading1'], alignment=1, spaceAfter=30,
        fontName='SimSun', fontSize=16
    )
    elements.append(Paragraph(title_text, title_style))

    # 2. 利率计算（新增优惠逻辑）
    original_annual_rate = Decimal(str(discount_info['original_rate']))
    discount_rate = Decimal(str(discount_info['discount_rate']))
    final_annual_rate = Decimal(str(discount_info['final_rate']))
    overdue_float = Decimal(str(loan_project_info.get('overdue_rate', 0.3)))
    overdue_annual_rate = final_annual_rate * (Decimal('1') + overdue_float)
    overdue_daily_rate = overdue_annual_rate / Decimal('365')

    # 转浮点便于展示
    ori_rate_float = float(original_annual_rate)
    discount_rate_float = float(discount_rate)
    final_rate_float = float(final_annual_rate)
    overdue_float_float = float(overdue_float)
    overdue_annual_float = float(overdue_annual_rate)
    overdue_daily_float = float(overdue_daily_rate)

    # 3. 合同基本信息表（新增优惠行）
    basic_info = [
        ["合同编号", f"HT-{application_info['application_id']}-{current_time.strftime('%Y%m%d')}"],
        ["签订日期", current_time.strftime("%Y年%m月%d日")],
        ["贷款人（乙方）", customer_info['name']],
        ["身份证号", customer_info['id_card']],
        ["联系电话", customer_info['phone']],
        ["贷款项目", loan_project_info['project_name']],
        ["审批金额（元）", f"{approval_info['approved_amount']:,.2f}"],
        ["贷款期限（月）", approval_info['approved_term_months']],
        ["基础年化利率", f"{ori_rate_float * 100:.4f}%"],
    ]
    # 有优惠时展示折扣信息
    if discount_rate_float > 0:
        basic_info.extend([
            ["利率折扣率", f"{discount_rate_float * 100:.4f}%"],
            ["优惠后年化利率", f"{final_rate_float * 100:.4f}%"],
        ])
    else:
        basic_info.append(["执行年化利率", f"{final_rate_float * 100:.4f}%"])
    # 逾期相关信息（原有逻辑）
    basic_info.extend([
        ["逾期利率上浮比例", f"{overdue_float_float * 100:.2f}%"],
        ["逾期年化利率", f"{overdue_annual_float * 100:.4f}%"],
        ["逾期日利率", f"{overdue_daily_float * 100:.6f}%"],
        ["还款方式", loan_project_info['repayment_method']]
    ])
    # 表格样式（原有逻辑）
    basic_table = Table(basic_info, colWidths=[150, 300])
    basic_table.setStyle(TableStyle([
        ('GRID', (0, 0), (-1, -1), 1, colors.black),
        ('FONTNAME', (0, 0), (-1, -1), 'SimSun'),
        ('FONTSIZE', (0, 0), (-1, -1), 12),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ('BACKGROUND', (0, 0), (0, -1), colors.lightgrey)
    ]))
    elements.append(basic_table)
    elements.append(Spacer(1, 20))

    # 4. 合同条款（新增优惠说明）
    terms_style = ParagraphStyle(
        'CustomTerm', parent=styles['Normal'], fontName='SimSun', fontSize=12, spaceAfter=10
    )
    elements.append(Paragraph("一、借款用途：本合同项下借款仅用于合法合规的个人消费/经营用途，不得挪作他用。", terms_style))
    elements.append(Paragraph(
        f"二、借款金额与期限：甲方（根号三机构）同意向乙方发放贷款人民币{approval_info['approved_amount']:,.2f}元，"
        f"贷款期限{approval_info['approved_term_months']}个月，自贷款发放日起计算。", terms_style
    ))
    # 利率条款（区分有/无优惠）
    if discount_rate_float > 0:
        elements.append(Paragraph(
            f"三、利率与还款：1. 本合同项下贷款基础年化利率为{ori_rate_float * 100:.4f}%，"
            f"乙方符合优惠政策条件，享受{discount_rate_float * 100:.4f}%利率折扣，最终执行年化利率为{final_rate_float * 100:.4f}%；"
            f"2. 乙方按{loan_project_info['repayment_method']}方式按月还款。", terms_style
        ))
    else:
        elements.append(Paragraph(
            f"三、利率与还款：本合同项下贷款年化利率为{final_rate_float * 100:.4f}%，"
            f"乙方按{loan_project_info['repayment_method']}方式按月还款。", terms_style
        ))
    # 违约责任（原有逻辑，调整为最终利率计算）
    elements.append(Paragraph(
        f"""四、违约责任：<br/>
        1. 乙方若逾期还款，系统将自动从乙方绑定账户扣取当期应还金额，扣取不成功将触发报警；<br/>
        2. 逾期利息按本合同约定计算（执行年化利率{final_rate_float * 100:.4f}%上浮{overdue_float_float * 100:.2f}%，
        即逾期年化利率{overdue_annual_float * 100:.4f}%、逾期日利率{overdue_daily_float * 100:.6f}%）；<br/>
        3. 逾期利息按日累加，并计入下期应还金额中，乙方需按期偿还。""",
        terms_style
    ))

    # 5. 签字区域（原有逻辑）
    customer_sign = customer_sign_name if is_signed else ""
    customer_date = current_time.strftime("%Y年%m月%d日") if is_signed else ""
    sign_table = Table([
        ["甲方（贷款机构）", "根号三机构", "乙方（借款人）", customer_info['name']],
        ["经办人：", auditor_id, "签字：", customer_sign],
        ["日期：", current_time.strftime("%Y年%m月%d日"), "日期：", customer_date]
    ], colWidths=[120, 130, 100, 130])
    sign_table.setStyle(TableStyle([
        ('GRID', (0, 0), (-1, -1), 1, colors.black),
        ('FONTNAME', (0, 0), (-1, -1), 'SimSun'),
        ('FONTSIZE', (0, 0), (-1, -1), 12),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
    ]))
    elements.append(Spacer(1, 30))
    elements.append(sign_table)

    return elements


# -------------------------- 对外暴露的统一生成函数 --------------------------
# def generate_loan_contract(
#         application_info, approval_info, customer_info, loan_project_info, auditor_id,
#         is_signed=False, sign_time=None, customer_sign_name=None
# ):
#     """
#     统一生成贷款合同（支持未签署/已签署状态）
#     :param is_signed: 是否已签署（默认False）
#     :param sign_time: 签署时间（已签署时必填）
#     :param customer_sign_name: 客户签字姓名（已签署时必填）
#     :return: PDF文件路径
#     """
#     # 校验已签署状态的必填参数
#     if is_signed and (not sign_time or not customer_sign_name):
#         raise ValueError("已签署状态需提供 sign_time 和 customer_sign_name 参数")
#
#     # 确保存储目录存在
#     if not os.path.exists(CONTRACT_BASE_DIR):
#         os.makedirs(CONTRACT_BASE_DIR)
#
#     # 生成文件名（区分未签署/已签署）
#     current_time = sign_time or datetime.datetime.now()
#     sign_suffix = "_signed" if is_signed else ""
#     contract_filename = (
#         f"loan_contract_{application_info['application_id']}{sign_suffix}_"
#         f"{current_time.strftime('%Y%m%d%H%M%S')}.pdf"
#     )
#     contract_path = os.path.join(CONTRACT_BASE_DIR, contract_filename)
#
#     # 创建PDF文档 + 构建内容 + 生成文件
#     doc = SimpleDocTemplate(contract_path, pagesize=A4)
#     content_elements = _build_contract_content(
#         application_info, approval_info, customer_info, loan_project_info,
#         auditor_id, is_signed, sign_time, customer_sign_name
#     )
#     doc.build(content_elements)
#
#     return contract_path

def generate_loan_contract(
        application_info, approval_info, customer_info, loan_project_info,
        auditor_id, discount_info=None, is_signed=False, sign_time=None, customer_sign_name=None
):
    """
    生成贷款合同PDF（新增discount_info参数）
    """
    if is_signed and (not sign_time or not customer_sign_name):
        raise ValueError("已签署状态需提供 sign_time 和 customer_sign_name 参数")

    # 确保存储目录存在
    if not os.path.exists(CONTRACT_BASE_DIR):
        os.makedirs(CONTRACT_BASE_DIR)

    # 生成文件名
    current_time = sign_time or datetime.datetime.now()
    sign_suffix = "_signed" if is_signed else ""
    contract_filename = (
        f"loan_contract_{application_info['application_id']}{sign_suffix}_"
        f"{current_time.strftime('%Y%m%d%H%M%S')}.pdf"
    )
    contract_path = os.path.join(CONTRACT_BASE_DIR, contract_filename)

    # 生成PDF（传入优惠信息）
    doc = SimpleDocTemplate(contract_path, pagesize=A4)
    content_elements = _build_contract_content(
        application_info, approval_info, customer_info, loan_project_info,
        auditor_id, discount_info, is_signed, sign_time, customer_sign_name
    )
    doc.build(content_elements)

    return contract_path
