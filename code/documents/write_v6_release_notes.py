"""Write a truthful author handoff only after the numerical additions are final."""
from document_common import *
import datetime

BOOT=ROOT/'02_analysis/joint_bootstrap'
b=load_json(BOOT/'full/summary.json')
assert b['B_success']==1000 and b['B_failed']==0
assert load_json(MAN/'manuscript_revised_content.json')['v6_status']['new_analyses_integrated']
intervals=rows(BOOT/'full/bootstrap_intervals.csv')
mc=rows(BOOT/'monte_carlo_quantile_audit.csv')
fmt=load_json(QA/'manuscript_format_and_citation_audit.json')
supp=load_json(MAN/'supplementary_content.json')
def bi(outcome,contrast,endpoint):
    r=select(intervals,outcome=outcome,contrast=contrast,endpoint=endpoint)
    return f"{100*float(r['lower_rd']):.2f}至{100*float(r['upper_rd']):.2f}"
d=select(mc,outcome='overall',contrast=PRIORITY[0],endpoint='death',quantile='0.975')
death=select(intervals,outcome='overall',contrast=PRIORITY[0],endpoint='death')
death_note=('区间仍在零以下，但上限接近零。' if float(death['upper_rd'])<0 else '区间包含零，说明该死亡组成差异的稳健性有限。')
report=f'''P06 V6 修订交付说明
日期：2026-11-08

本轮处理结果
保留原研究内容与临床主线，完成投稿准备度复核提出的补强。没有删除原有队列、三个主要比较、五项ADL活动、并存困难负担、死亡、自评健康、支持队列或预测分析；不显著结果与来源差异继续完整报告。原始数据库、V4和V5冻结版本未被覆盖。

一、文章仍然回答什么临床问题
1. 老人自我感觉健康良好，能否据此放心？客观体重和握力同时下降者，下一波ADL困难或死亡风险为14.72%，稳定体重且握力未下降者为8.79%，调整风险差5.93个百分点。主分析95%CI为3.73至8.12个百分点；新增家庭聚类敏感性为3.70至8.15个百分点。
2. 体重下降和握力下降是否提示同样的问题？原先复合结局的直接比较不明确，但其次要组成呈不同方向：单纯握力下降较单纯体重下降多2.40个百分点ADL困难，死亡低1.05个百分点。两者不能简单排成统一严重程度等级。死亡前发生的功能困难未被观察到，不能据此认为体重下降对功能更安全。
3. 哪些日常活动值得具体询问？穿衣是单纯握力下降与单纯体重下降比较中最清楚的探索性差异，风险差2.04个百分点，并通过两种多重比较校正。洗澡、进食、上下床、如厕及多项困难均保留完整结果。良好自评内双重下降的功能风险值得关注，但没有证明自评健康存在总体交互作用。
4. 能否直接用于个人风险计算？变化史的增量预测收益小且不一致。因此本文的临床价值仍在于识别值得进一步询问和评估的变化模式，未建立可直接部署的临床评分。

二、新增的实质性证据
家庭与可用原始抽样单位协方差：500个均值模型全部收敛，无惩罚升级；570行比较完整保留，原始点估计逐值一致。HRS按56层、112个抽样单位处理后，良好自评内双重下降风险差5.42个百分点，95%CI为2.93至7.90。CHARLS另做社区聚类；ELSA仅有可用家庭编号。该分析处理聚集相关，不等于有全国代表性的纵向抽样权重。单纯握力下降对单纯体重下降的穿衣比较仍通过两种多重校正；同一比较的洗澡结果及良好自评内双重下降的穿衣结果，家庭聚类后的BH q均为0.0504，略高于预定阈值。完整效应量和区间继续保留。

完整流程重抽样：固定1,000次全部成功，共{b['outcome_fits']:,}次结局模型拟合，{b['fallback']}次惩罚升级。前三队列内按人共享重抽样，重新生成插补、拟合观察权重和全部七类结局，保留原20次插补的主点估计。主要百分位区间（单位均为百分点）：
— 良好自评内双重下降的困难或死亡风险差：{bi('overall',PRIORITY[2],'adverse')}。
— 单纯握力下降对单纯体重下降的ADL困难风险差：{bi('overall',PRIORITY[0],'adl')}。
— 同一比较的死亡风险差：{bi('overall',PRIORITY[0],'death')}。{death_note}
— 同一比较的穿衣困难风险差：{bi('dressing',PRIORITY[0],'adl')}。
死亡比较上限的有限重抽样蒙特卡洛范围为{100*float(d['MC_lower']):.3f}至{100*float(d['MC_upper']):.3f}个百分点；这衡量分位数的模拟误差，不是另一个临床效应置信区间。全部69类对比和尾部诊断均存档，未按显著性选择呈现。
相较200次版本，69个区间中有3个次要或探索性区间由不跨零变为跨零：双重下降对单纯体重下降的总体ADL组成（{bi('overall',PRIORITY[1],'adl')}个百分点）、负担模型中对应的任一困难（{bi('burden',PRIORITY[1],'adl')}）、以及单纯握力对单纯体重下降的进食困难或死亡（{bi('eating',PRIORITY[0],'adverse')}）。这些变化已写入补充结果。三个优先复合结局比较及P1的ADL/穿衣发现保留原解释，没有用“全部结果稳健”掩盖边界变化。

一年死亡资料核验：从完整19,310人名册重新核查各来源。HRS的10,764人中，10,723人有足够访谈死亡年月/周年存活证据用于分析；166例月12以内死亡，一年死亡率1.55%（95%CI 1.34%至1.81%）。41例已知死亡缺足够时间证据者不被当作存活者；40例提前删失中39例没有landmark后的随访。跨周年月处理的敏感性为1.43%（1.22%至1.68%）。
HRS公开NDI字段NMONTH实际为季度，死亡报告日期不是死亡发生日期；这些语义及与存活记录冲突的日期均已核验。CHARLS和ELSA仍不支持同精度完整一年点估计。完整三队列的一年死亡可识别范围为0.88%至3.53%，它不是95%CI，也不替代原本下一波结局。

三、稿件与材料
正文按自评健康良好时的核心风险、两类客观下降的不同组成、具体自理活动、困难负担及跨队列证据展开。摘要为{fmt['abstract_words_excluding_headings']}词，正文{fmt['main_words']}词，主参考文献{fmt['main_references']}篇。统计方法集中于Methods与补充方法，Discussion增加了医生可以具体询问什么，同时保留研究未验证干预获益的边界。
保留4张主图和3张主表，共7项主展示；9张补图、{len(supp['tables'])}张补表。分图字母改为小写，队列国家名称、顺序和颜色一致。原主表及主图科学数据未改变；S7使用最终1,000次结果。文档逐页渲染复核，完整Supporting Information.pdf包含文字、表格、参考文献、图注及9张矢量补图。

四、目前仍需清楚认识的边界
作者、单位、伦理、基金、利益冲突和其他事实声明按约定留待作者补齐。除此之外，最明确的期刊特异报告偏离仍是：现有资料不能提供全体19,310人的统一一年死亡点估计及95%CI。稿件、补充材料和投稿信已给出可核实的HRS结果、全样本范围及解释；编辑尚未确认接受这种安排。技术QA通过不能写成期刊已豁免或保证送审。
研究仍属观察性临床关联研究；两次测量、入组前存活/完成检测选择、未完全统一的时间间隔、未知结局及认知/抑郁/关节病等残余差异仍限制因果解释。具体ADL项目为结果知晓后的探索性延伸。新增核查增强可信度，但不能自动换算成更高的录用概率或制造已验证的诊疗效果。

五、使用文件
正式投稿工作包：09_release/P06_JCSM_V6_submission_materials_20261108.zip。
代码与汇总结果包：09_release/P06_JCSM_V6_reproducibility_20261108.zip。
按UPLOAD_MAP_CN.txt选择上传文件；不要重复上传PDF/TIFF同图或混入旧版S7。个体数据、家庭链接和死亡日期记录均未进入发布包。未向期刊或任何其他人发送材料。
'''
(ROOT/'V6_REVISION_REPORT_CN.txt').write_text(report,encoding='utf-8')
compliance=f'''P06 V6 technical/reporting crosswalk, 8 November 2026

Official guide: https://onlinelibrary.wiley.com/page/journal/1353921906009/homepage/forauthors.html
The guide was checked during the readiness review and V6 work. This record separates document compliance from scientific and source-data limitations.

Title: {fmt['title_words']} words / {fmt['title_characters']} characters.
Structured abstract: {fmt['abstract_words_excluding_headings']} words (limit 400); age, SD, sex distribution, sample size, events and source-limited one-year mortality/CI reported.
Main text: {fmt['main_words']} words (limit 4,500).
Main references: {fmt['main_references']} (limit 40); original verified references retained.
Main displays: 4 figures + 3 tables = 7 (limit 8); no figure exceeds 6 panels.
Figures: lowercase panels; PDF embedded fonts; 600-dpi RGB TIFF; consistent source/country labels and order; no claimed mandatory journal colour palette.
Supplement: {len(supp['tables'])} tables and 9 figures; a complete PDF with article/journal and author-completion front matter is included in the upload package; editable Word and original figures retained separately.
STROBE: locations and caveats updated. Statement on generative artificial intelligence use present. Author factual fields intentionally pending.

Residual journal-specific reporting limitation: the HRS date-ascertained one-year estimate is not a complete three-cohort estimate. CHARLS/ELSA date precision and missingness do not identify a uniform one-year point with a 95% CI. Complete-cohort identification bounds and source audit are supplied; the draft cover letter explains the arrangement. No editorial waiver or acceptance has been obtained.

Final technical quality records and archive checks must pass separately. Passing these checks does not certify absence of the stated reporting limitation or of observational-study limitations.
'''
(ROOT/'00_journal/V6_COMPLIANCE_STATUS_EN.txt').write_text(compliance,encoding='utf-8')
print('Wrote author handoff and compliance crosswalk from final results.')
