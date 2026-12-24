"""Build English and Chinese reports from E_Analysis.py outputs."""
from pathlib import Path
import pandas as pd
from docx import Document
from docx.shared import Pt, Cm, RGBColor
from docx.oxml import OxmlElement as element
from docx.oxml.ns import qn
from docx.enum.text import WD_ALIGN_PARAGRAPH as Align
from docx.enum.table import WD_CELL_VERTICAL_ALIGNMENT as Vertical
from statsmodels.stats.multitest import multipletests

ROOT = Path(__file__).resolve().parent
O = ROOT/'results'
def load(name):
    return pd.read_csv(O/(name+'.csv'))
all_est = load('estimates')
data = all_est[all_est['sample'].eq('Main') & all_est.step.eq(3)]
gross,votes,pair = data.outcome.unique()
features = list(data.feature.unique())
fit = load('fit')
def sig(x):
    return '***' if x<.01 else '**' if x<.05 else '*' if x<.1 else ''
def num(x):
    return f'{x:+.2f}'.replace('-','−')
def pct(x):
    return num(x)+'%'
def pv(x):
    return '<.0001' if x<.0001 else f'{x:.4f}'.lstrip('0')
def part(sample='Main',y=gross,step=3):
    a=all_est[(all_est['sample']==sample)&(all_est.outcome==y)&(all_est.step==step)].set_index('feature').loc[features].copy()
    a['adj']=multipletests(a.p,method='holm')[1]
    return [pct(r.beta_pct)+sig(r.adj) for r in a.itertuples()]
def font(r,size=11.5,b=False,i=False):
    r.font.name='Times New Roman'
    r._element.get_or_add_rPr().rFonts.set(qn('w:eastAsia'),'Noto Serif CJK SC')
    r.font.color.rgb=RGBColor(0,0,0)
    r.font.size=Pt(size)
    r.bold=b
    r.italic=i
    return r
def fmt(p,after=5,before=0,leading=15):
    a=p.paragraph_format
    a.space_before=Pt(before)
    a.space_after=Pt(after)
    a.line_spacing=Pt(leading)
    a.widow_control=True
def line(s,size=11.5,b=False,after=6,before=0,lead=None,center=False,style=None):
    p=doc.add_paragraph(style=style)
    fmt(p,after,before,lead or (size*1.38 if cn else size*1.29))
    if center: p.alignment=Align.CENTER
    font(p.add_run(s),size,b)
    return p
def L(en,zh):
    return zh if cn else en
def body(en,zh):
    line(L(en,zh))
def sub(en,zh):
    line(L(en,zh),13,True,4,4,style='Heading 2')
def note(en,zh):
    line(L(en,zh),10,False,6,2)
def title(en,zh):
    p=line(L(en,zh),20,True,10,0,26,style='Heading 1')
    if len(doc.paragraphs)>1: p.paragraph_format.page_break_before=True
def tab(label,cols,rows,widths,size=10.5,left=(0,),bold=()):
    line(label,11.3,True,4,4)
    t=doc.add_table(rows=0,cols=len(cols))
    t.autofit=False
    for col,w in zip(t.columns,widths): col.width=Cm(w)
    for j,row in enumerate([cols]+rows):
        tr=t.add_row()
        tr._tr.get_or_add_trPr().append(element('w:cantSplit'))
        for k,(cell,val,w) in enumerate(zip(tr.cells,row,widths)):
            cell.width=Cm(w)
            cell.vertical_alignment=Vertical.CENTER
            props=cell._tc.get_or_add_tcPr()
            fill=element('w:shd')
            fill.set(qn('w:fill'),'EEDFDA' if j==0 else ('F9F5F1' if j%2==0 else 'FFFFFF'))
            props.append(fill)
            bd=element('w:tcBorders')
            for side in (['top','bottom'] if j==0 else ['bottom']):
                l=element('w:'+side)
                for attr,v in dict(val='single',sz='7' if j in (0,len(rows)) else '3',color='262020' if j in (0,len(rows)) else 'D5CBC7').items():
                    l.set(qn('w:'+attr),v)
                bd.append(l)
            props.append(bd)
            p=cell.paragraphs[0]
            fmt(p,3,3,size*(1.35 if cn else 1.19))
            p.alignment=Align.LEFT if k in left else Align.RIGHT
            font(p.add_run(str(val)),size,j==0 or j in bold)
    if not cn:
        pd.DataFrame(rows,columns=cols).to_csv(O/(label.split('.')[0].replace(' ','_')+'.csv'),index=False)
def fig(k,en,zh,width=16.6):
    line(L(en,zh),11.2,True,3,5)
    p=doc.add_paragraph()
    p.alignment=Align.CENTER
    fmt(p,4)
    p.paragraph_format.line_spacing=1
    p.add_run().add_picture(str(O/f'Figure_E{k}.png'),width=Cm(width))
def eq(items):
    p=line('',13,False,8,3,20,True)
    for s in items:
        r=font(p.add_run(s.lstrip('_')),13,False,True)
        if s.startswith('_'):r.font.subscript=True

def make():
    global doc
    doc=Document()
    doc.core_properties.author='Team 6'
    doc.core_properties.title=L('Movie posters and opening-weekend revenue','电影海报与首周末票房')
    sec=doc.sections[0]
    sec.page_width=Cm(21);sec.page_height=Cm(29.7)
    sec.left_margin=sec.right_margin=Cm(2.05)
    sec.top_margin=Cm(2.05);sec.bottom_margin=Cm(1.95)
    sec.header_distance=sec.footer_distance=Cm(.95)
    for name in ['Normal','Heading 1','Heading 2','Header','Footer']:
        st=doc.styles[name]
        st.font.name='Times New Roman'
        st.font.color.rgb=RGBColor(0,0,0)
        st._element.get_or_add_rPr().rFonts.set(qn('w:eastAsia'),'Noto Serif CJK SC')
    p=sec.header.paragraphs[0]
    font(p.add_run(L('TEAM 6     /     MOVIE POSTERS                                          EMPIRICAL ANALYSIS','第六组     /     电影海报研究                                                          实证分析')),9,True)
    p=sec.footer.paragraphs[0];p.alignment=Align.RIGHT
    font(p.add_run(L('Unstructured Data Analytics      /      ','非结构化数据分析      /      ')),9)
    n=element('w:fldSimple');n.set(qn('w:instr'),'PAGE');p._p.append(n)
    names=L(['Hotspot share','Compactness','Face area gap','Face contrast'],['热点占比','空间紧凑度','人脸面积差','人脸纹理对比'])
    title('Movie posters and opening-weekend revenue','电影海报设计与首周末票房')
    body('Which aspects of a poster distinguish films that earn more on opening weekend at a comparable release scale? We estimate associations with North American opening gross and use cumulative IMDb votes to examine whether the same visual patterns extend to audience participation over a longer period.','在开画规模相近时，哪些海报特征与更高的北美首周末票房相关？我们以首周末票房为主要结果，进一步考察相同的视觉特征与更长时间内累积的 IMDb 投票数是否也有关联。')
    sub('Empirical model','实证模型')
    eq(['Y','_ik',' = α','_k',' + β','_Hk',' H','_i',' + β','_Ck',' C','_i',' + β','_Gk',' G','_i',' + β','_Fk',' F','_i',' + γ','_k','′ X','_i',' + δ','_k',' ln T','_i',' + ε','_ik'])
    body('Each observation i is a film. For the primary outcome, Y is ln(opening gross in USD). For the secondary outcome, Y is ln(1 + IMDb votes recorded on December 11, 2026). We estimate each equation k separately by ordinary least squares on the same 1,037 films.','每部影片 i 对应一条记录。主结果 Y 为北美首周末票房（美元）的自然对数。辅助结果为截至 2026 年 12 月 11 日的 IMDb 累计投票数加 1 后取自然对数。两条方程 k 使用同一批 1,037 部影片，分别用普通最小二乘法估计。')
    body('Each β gives the log outcome difference per standard deviation (SD) of one poster feature. X contains film controls and γ their slopes. T counts opening theaters and δ measures the elasticity with respect to theater count. Each equation has its own intercept α and residual ε.','四个 β 分别对应四项标准化海报特征。X 为影片控制变量，γ 为对应系数。T 为首周末上映影院数，δ 为结果变量相对于影院数的弹性。α 为截距，ε 为残差，各方程独立估计这些参数。')
    tab(L('Table E1. What a one-SD difference represents','表 E1　各项海报特征的含义与一个标准差的大小'),L(['Feature','Measurement on the full poster','1 SD'],['特征','计算方式','1 SD']),[
    ['H   '+names[0],L('Share of detail in the 14 busiest of 54 tiles, adjusted for the share under uniform detail.','将海报划为 54 格，计算细节最丰富的 14 格所占的细节份额，再按均匀分布基准缩放。'),'0.1500'],
    ['C   '+names[1],L('Higher values indicate a smaller weighted spread of detail around its center.','根据细节到其加权中心的距离衡量分布范围。数值越高，细节分布越紧凑。'),'0.0776'],
    ['G   '+names[2],L('Largest minus second-largest face box, divided by poster area. A single face has a zero runner-up.','最大与次大人脸框的面积差占画面的比例。仅有一张人脸时，次大人脸面积记为零。'),L('9.56 pp','9.56百分点')],
    ['F   '+names[3],L('Normalized difference in texture between the largest face box and the adjacent band, excluding other faces.','最大人脸框内与其周围区域的标准化纹理差。周围区域剔除其他人脸。'),'0.1364']],[4.1,9.8,3.0],10.5,(0,1))
    sub('Sample and interpretation','样本与系数解释')
    body('The 2012–2023 archives contain 2,139 opening records. Title matching and eligibility checks retain 1,597 English-language, nonanimated films of at least 60 minutes. We link 1,523 posters and exclude Tenet because its opening window combines receipts from different periods. Of 1,522 comparable openings, 289 lack a detectable face and 196 further films lack a production budget.','2012—2023 年共 2,139 条开画记录。匹配片名并筛选英语原声、非动画、片长至少 60 分钟的影片后，1,597 部符合条件，其中 1,523 部有海报。《信条》合并了不同时段的票房，剔除后剩 1,522 部。289 张海报未检测到人脸，另有 196 部缺少制作预算。')
    body('We standardize each poster feature once on the main sample. Holding the other predictors fixed, 100 × [exp(β) − 1] gives the percentage difference in the conditional geometric mean per SD. A coefficient of 0.083, for instance, corresponds to about 8.65%.','用主样本均值和标准差统一标准化各项特征。其他变量相同时，特征每高一个标准差，结果的条件几何均值相差 100 × [exp(β) − 1]%。例如 β 约为 0.083，对应约 8.65% 的差异。')
    title('Why the model adjusts for film characteristics','为什么需要控制影片特征')
    body('The same production and distribution decisions can shape both the artwork and the audience a film reaches. The literature motivates the controls below. The proposed links to H, C, G and F are hypotheses about poster design. Table E2 measures their strength in this sample.','制作与发行决策可能同时影响海报设计和受众范围。下列文献为控制变量的选择提供依据。各变量与 H、C、G、F 的设计联系属于可检验的推测，表 E2 给出本样本中的实际关联强度。')
    items=[
    ('Genre','类型','Action montages can spread detail across scenes (H, C), while portraits and ensembles differ in face size and texture (G, F). Genres also attract distinct audiences (Ivasic-Kos et al., 2014; Schreiner et al., 2025).','动作片常用多场景拼接，影响 H、C。人物特写和群像会改变 G、F。不同类型也面向不同受众（Ivasic-Kos et al., 2014；Schreiner et al., 2025）。'),
    ('Release year','上映年份','Design conventions for layering, cropping and retouching can shift all four scores. Year indicators absorb shared market conditions and differences in time available to vote (Ferriani et al., 2009).','拼贴、裁切和修图惯例随时间变化，可能影响四项指标。年份也对应票价、市场环境和投票累积时长（Ferriani et al., 2009）。'),
    ('Production budget','制作预算','Large productions can feature elaborate settings (H, C) or extensive cast imagery and retouching (G, F). Investment also tracks expected demand and promotional capacity (Schreiner et al., 2025).','制作规模可能影响布景层次（H、C）、明星阵容及修图方式（G、F），也与预期需求和宣传资源有关（Schreiner et al., 2025）。'),
    ('Runtime','片长','A longer film may offer more scenes and characters to depict (H, C, G) and busier backgrounds around faces (F). Duration constrains screenings and audience time (Bruno et al., 2023).','片长可能反映可展示的场景和角色数量（H、C、G），也会影响人物周围的背景选择（F）。时长还限制排片与观众的时间安排（Bruno et al., 2023）。'),
    ('Lead credits','主演履历','A familiar lead can anchor a close-up, concentrating detail (H, C) and emphasizing one face (G, F). Recognition may independently attract viewers and voters (Hofmann et al., 2017).','熟悉的主演可能获得更多特写，改变细节布局（H、C）及人脸大小和质感（G、F）。知名演员也可能直接吸引观众和投票者（Hofmann et al., 2017）。'),
    ('Opening theaters','首周末影院数','Wide campaigns may use a simpler layout (H, C) and prominent faces (G, F). Bookings reflect expected demand and limit ticket availability. Conditioning on reach compares similarly distributed films (Elberse & Eliashberg, 2003).','广泛发行的宣传可能采用更简洁的布局（H、C）并突出人物（G、F）。影院数受需求预期影响，也制约购票机会。控制后比较开画规模相近的影片（Elberse & Eliashberg, 2003）。')]
    for a,b,c,d in items:
        p=line('',after=5,lead=14.6)
        font(p.add_run(L(a+'.  ',b+'　')),11,True)
        font(p.add_run(L(c,d)),11)
    links=load('links').pivot(index='block',columns='target',values='partial_r2_pct')
    rows=[]
    for item,(en,zh,_,_) in zip(['Genre','Year','Budget','Minutes','Credits','Theaters'],items):
        vals=links.loc[item,features+[gross,votes]]
        rows.append([L(en,zh)]+[f'{v:.2f}' if v>=.005 else '<0.01' for v in vals])
    tab(L('Table E2. Partial R² of each control block (%)','表 E2　各控制变量组的偏 R²（%）'),[L('Control','控制项'),'H','C','G','F',L('Gross','票房'),L('Votes','投票')],rows,[4.45,2,2,2,2,2.25,2.2])
    note('Each cell is the fraction of remaining variance explained by adding that control to a regression of the column variable on the remaining controls and other poster features. Outcomes are logged. Values for multi-indicator blocks include all their terms.','以各列为因变量，先控制其余控制项及其他海报特征，再加入该行变量，计算它解释的剩余方差比例。两个结果取对数。类型和年份均按整组计算。')
    body('Genre has the strongest measured link to all four features. Prior credits explain under 0.01% of residual G variation. Credits provide only a limited proxy for star appeal.','类型与四项特征的关联都最强。主演履历对 G 剩余方差的解释比例低于 0.01%，以作品数量衡量明星吸引力存在局限。')
    title('Opening revenue and cumulative participation','首周末票房与累计投票')
    body('The four poster features jointly predict opening gross conditional on film characteristics and theater count, F(4, 1000) = 3.36, p = .0096***. They raise R² from 87.06% to 87.26%, a gain of 0.20 percentage points. Release scale and film characteristics account for most of the variation across titles.','在控制影片特征与开画影院数后，四项海报特征对首周末票房的联合检验为 F(4, 1000) = 3.36，p = .0096***。加入四项特征后，R² 从 87.06% 增至 87.26%，提高 0.20 个百分点。影片间的大部分票房差异已由影片属性和发行规模解释。')
    rows=[]
    for label,y in [(L('Gross','票房'),gross),(L('Votes + 1','投票数 + 1'),votes)]:
        for j,r in enumerate(data[data.outcome==y].itertuples()):
            rows.append([label if not j else '',names[j],pct(r.beta_pct)+sig(r.holm_p),f'[{num(r.low_pct)}, {num(r.high_pct)}]',pv(r.p)+sig(r.p),pv(r.holm_p)+sig(r.holm_p)])
    tab(L('Table E3. Conditional percentage differences per SD, 1,037 films','表 E3　各特征每高一个标准差对应的百分比差异，1,037 部影片'),L(['Outcome','Feature','Difference','95% CI (%)','Raw p','Holm p'],['结果','特征','差异','95% 区间 (%)','原始 p','Holm p']),rows,[2.35,3.75,2.75,3.8,2.2,2.05],10,(0,1),[2,7])
    note('Stars on differences use Holm p values for the four tests within each outcome. Stars in the raw p column use individual tests. * p < .10, ** p < .05, *** p < .01. Intervals are pointwise 95% HC3 intervals.','差异列的星号按每个结果内四项检验的 Holm 校正值标注。原始 p 列按单项检验标注。* p < .10，** p < .05，*** p < .01。图表中的 95% 区间按单项 HC3 检验计算。')
    fig(1,'Figure E1. Estimated differences and 95% intervals','图 E1　两类结果的估计差异与 95% 区间')
    note('Filled markers identify estimates significant at 10% or better after Holm adjustment. The vertical line marks zero.','实心点表示经 Holm 校正后在 10% 或更严格的水平上显著，竖线表示零。')
    body('For opening gross, compactness is significant at 5%. Hotspot share and face contrast are significant at 10% after adjustment. All three meet 5% in individual tests. The face area gap has a small positive estimate with plausible values on either side of zero.','首周末票房方面，空间紧凑度在 5% 水平显著，热点占比与人脸纹理对比经校正后在 10% 水平显著。按单项检验，三者均达到 5%。人脸面积差的点估计略为正，其区间同时涵盖正值与负值。')
    body('For IMDb participation, only the face area gap reaches 5% after correction. The joint test gives p = .0677* and R² rises by 0.40 percentage points. The positive face contrast estimate falls just short of 10% even before adjustment.','IMDb 投票方面，只有人脸面积差经校正后达到 5%。四项联合检验 p = .0677*，R² 提高 0.40 个百分点。人脸纹理对比的估计值为正，原始 p 值也略高于 0.10。')
    note('In supplementary tests, the two detail slopes jointly differ from zero for opening gross (p = .0168**) and the two face slopes jointly differ from zero for votes (p = .0137**). These are unadjusted block tests.','补充检验中，两个细节特征对票房的联合检验 p = .0168**，两个人脸特征对投票的联合检验 p = .0137**。这两项是未经校正的分组检验。')
    title('How release scale changes the comparison','发行规模如何改变票房比较')
    body('M1 includes all four poster measures. M2 adds genre, year, production budget, runtime and lead credits. M3 adds opening theaters. Using identical films at each step isolates the change in adjustment.','M1 同时纳入四个海报指标。M2 加入类型、年份、制作预算、片长和主演履历。M3 再加入首周末影院数。三个模型使用完全相同的影片，便于识别控制项如何改变估计。')
    cols=[part('Main',y,k) for y in [gross,votes] for k in [1,2,3]]
    tab(L('Table E4. Percentage differences as controls enter','表 E4　逐步加入控制变量后的百分比差异'),[L('Feature','特征')]+[a+' M'+str(k) for a in L(['Gross','Votes'],['票房','投票']) for k in [1,2,3]],[[names[j]]+[c[j] for c in cols] for j in range(4)]+[[L('Adjusted R²','调整 R²')]+[f'{fit[(fit["sample"]=="Main")&(fit.outcome==y)&(fit.step==k)].adjusted_r2.iloc[0]:.3f}' for y in [gross,votes] for k in [1,2,3]]],[3.4]+[2.25]*6,9.5)
    note('Holm adjustment within each column. M1 and M2 describe intermediate comparisons. M3 is the primary specification.','每列分别进行 Holm 校正。M1、M2 展示中间比较，M3 为主模型。')
    fig(2,'Figure E2. Opening gross before and after conditioning on distribution','图 E2　控制发行规模前后的首周末票房估计')
    sub('Why the hotspot estimate changes sign','热点占比为何由负转正')
    body('Using the M2 predictors in a separate theater-count regression, a one-SD higher hotspot share corresponds to 26.23% fewer opening theaters (95% CI −39.62% to −9.86%). Greater reach is strongly associated with receipts. The narrower releases pull the M2 estimate down to −10.30%. At the same theater count, the comparison changes to +8.65%. Both estimates can hold if distinctive artwork is common among smaller releases.','用 M2 的解释变量预测影院数，热点占比每高一个标准差，开画影院数平均少 26.23%（95% 区间为 −39.62% 至 −9.86%）。影院数与票房高度相关。发行范围较窄的影片拉低了 M2 的估计值（−10.30%）。在相同影院数下比较，估计转为 +8.65%。若小规模发行更常采用局部细节鲜明的海报，两种结果可以同时成立。')
    sub('A strong focal point can coexist with a separate title','视觉重点与片名可以分布在不同位置')
    body('H measures how much detail the busiest tiles contain. C measures how close the detail lies together. A textured portrait above a distinct title can score high on H while keeping C modest. Crowding the title next to the portrait may increase C without adding a second visual entry point. Attention research gives a reason to test this distinction (Pieters et al., 2010).','H 衡量细节集中在最繁忙网格中的份额，C 衡量这些细节在空间上靠得多近。上方的特写和下方醒目的片名可以同时产生高 H 和较低的 C。把片名紧贴人脸可能提高 C，也可能使两者争夺同一位置的注意力。这一区分可通过注意力实验检验（Pieters et al., 2010）。')
    body('In an exploratory M3 contrast, raising H and C together by one SD each gives −0.65% (95% CI −6.00% to +5.00%). Raising H while lowering C by the same amount gives +18.82% (+5.38% to +33.98%). Both contrasts use the covariance of the two slopes. A randomized poster test would establish whether repositioning the title changes purchases.','在探索性组合检验中，H 和 C 各提高一个标准差时，票房差异为 −0.65%（95% 区间 −6.00% 至 +5.00%）。H 提高、C 降低各一个标准差时，差异为 +18.82%（+5.38% 至 +33.98%）。两项区间均计入斜率之间的协方差。同一部电影移动片名后的购票变化仍需随机实验检验。')
    title('What carries over to IMDb voting?','哪些关联延续到 IMDb 投票？')
    body('Opening gross records ticket revenue over a short release window. Ratings can accumulate through overseas releases, streaming and later discovery. Viewers also choose whether to vote. Word of mouth begins before release and can already influence the first weekend (Liu, 2006). The two measures differ in audience, geography and behavior as well as timing.','首周末票房记录短期购票收入。海外发行、流媒体上线和后续观看都可能带来新投票，观众还会自行决定是否参与评分。口碑在上映前便已形成，也可能影响首周末收入（Liu, 2006）。两个结果同时存在时间跨度、受众、地域和行为上的差别。')
    sub('The clearest difference concerns face size','人脸面积差的跨结果差异最明确')
    body('A one-SD wider gap between the largest and next-largest face corresponds to 8.37% more votes plus one and 0.73% higher opening gross. A featured performer may make a film easier to recognize in later searches. An established fan base could also encourage voting and motivate the studio to emphasize the performer. The data cannot distinguish these explanations.','最大与次大人脸的面积差每高一个标准差，IMDb 投票数加 1 高 8.37%，首周末票房高 0.73%。突出单一人物可能帮助观众在日后搜索时辨认影片。演员原有的粉丝群也可能同时促使片方突出其形象，并带来更多投票。现有数据难以区分这两种解释。')
    body('To test the difference directly, we standardize each log outcome and regress their within-film difference on M3 predictors. A negative coefficient indicates a larger standardized slope for votes. The joint test across all four differences gives p = .0473**.','为直接检验差异，我们将两个对数结果分别标准化，以同一部电影的标准化票房减去标准化投票数，再用 M3 的解释变量回归。负值表示投票方程中的标准化斜率更大。四项差异联合检验 p = .0473**。')
    rows=[]
    for j,r in enumerate(load('paired_details').itertuples()):
        rows.append([names[j],f'{r.gross_std:+.3f}',f'{r.votes_std:+.3f}',f'{r.beta:+.3f}'+sig(r.holm_p),f'[{r.pointwise_low:+.3f}, {r.pointwise_high:+.3f}]',pv(r.holm_p)+sig(r.holm_p)])
    tab(L('Table E5. Paired differences in outcome SDs per feature SD','表 E5　配对差异，单位为结果变量的标准差'),L(['Feature','Gross','Votes','Difference','Bootstrap 95% CI','Holm p'],['特征','票房','投票','差值','自助法 95% 区间','Holm p']),rows,[3.7,1.9,1.9,2.7,4.4,2.3],10.2)
    fig(3,'Figure E3. Paired bootstrap distributions across 5,000 film resamples','图 E3　以影片为单位配对重抽 5,000 次的斜率差分布')
    note('Both outcomes travel together in each draw. Lines show pointwise percentile intervals. Holm p values use HC3 tests in the paired regression. Standardized differences have SD units.','每次重抽保留同一影片的两个结果，线段为单项百分位区间。Holm 校正基于配对回归的 HC3 检验。标准化差值以标准差为单位。')
    body('Only G differs at 5% after adjustment. H and C show stronger patterns at opening in the separate regressions, but the direct comparisons remain imprecise. Face contrast has similar percentage estimates in both equations.','校正后仅 G 的跨结果差异达到 5%。分开看时，H 与 C 在首周末的关联更明显，但配对比较仍有较大不确定性。人脸纹理对比在两个模型中的百分比估计相近。')
    body('The opening window gives viewers little time to learn about a new release. A distinct layout could help them notice a film quickly. As recommendations and reviews accumulate, those cues may matter less. Tracking poster exposure and vote dates would allow a direct test of that timing hypothesis.','开画时，观众了解新片的时间较短，鲜明的构图可能便于快速识别影片。之后，随着推荐和影评增加，观众对海报线索的依赖可能减弱。若记录海报曝光和投票日期，就能更直接地检验这一时间机制。')
    title('Robustness across films and specifications','样本与模型设定的稳健性')
    body('The compactness estimate stays negative across every four-feature comparison below. Its magnitude varies with release scale. The hotspot and face contrast estimates are positive throughout, with greater variation in statistical precision.','下表各组四特征模型中的空间紧凑度估计均为负，幅度随发行条件变化。热点占比与人脸纹理对比的点估计均为正，但统计精度随模型设定而变化。')
    specs=['Main','600+ theaters','Excluding 2020-2021','Including missing budgets','Omit corrected film','Cubic reach','Distributor labels','Distributor and cubic reach','Add both benchmarks','Rated films','Rated films plus age']
    labs=L(['Main model','600+ theaters','Omit 2020–21','Impute budget','Omit corrected film','Cubic reach','Distributor','Distributor + cubic','Visual benchmarks','Rated subsample','Add age rating'],['主模型','至少 600 家影院','剔除 2020—2021','补入缺预算影片','剔除预算更正影片','影院数三次项','发行商','发行商与三次项','视觉基准','有分级子样本','再加年龄分级'])
    rows=[]
    for name,lbl in zip(specs,labs):
        row=fit[(fit['sample']==name)&(fit.outcome==gross)&(fit.step==3)].iloc[0]
        rows.append([lbl,f'{row.n:,}',*part(name),part(name,votes)[2]])
    tab(L('Table E6. Four opening estimates and the vote estimate for face area gap','表 E6　首周末四项估计与投票方程的人脸面积差估计'),L(['Model','N','Gross H','Gross C','Gross G','Gross F','Votes G'],['模型','N','票房 H','票房 C','票房 G','票房 F','投票 G']),rows,[3.85,1.35,2.3,2.45,2.05,2.3,2.6],9.6,bold=[1])
    note('All rows use main-sample SDs. Stars use Holm p values within each outcome and specification. The last two rows compare the same 276 films.','各行统一使用主样本标准差。星号按该模型、该结果内四项检验的 Holm 校正值标注。末两行使用相同的 276 部影片。')
    fig(4,'Figure E4. Two focal estimates across sample restrictions','图 E4　样本筛选对两项主要估计的影响')
    body('Films without budget data opened in a median of 106.5 theaters, compared with 2,737 for the main sample. To include these 196 titles we impute the yearly median log budget and flag missingness. Both focal estimates remain within one percentage point of M3. Excluding the film whose budget was corrected from $5 to $5 million also has little effect.','缺少预算的 196 部影片开画影院数中位数为 106.5 家，主样本为 2,737 家。以同年对数预算中位数补缺并加入缺失标记后，两项主要估计与 M3 相差均不到 1 个百分点。剔除制作预算由 5 美元更正为 500 万美元的影片，结论也相近。')
    body('When we omit F and include 238 more budgeted films without detected faces, the gross estimate for C moves from −8.72% to −5.45%. The wider sample weakens the association. Deleting one film at a time moves the four-feature compactness estimate only within −9.01% to −7.87%.','删去 F 后，在主样本中 C 的票房估计为 −8.72%。再纳入 238 部有预算但未检测到人脸的影片，估计减弱至 −5.45%。在四特征主模型中逐部剔除影片，C 的估计范围为 −9.01% 至 −7.87%。')
    title('Distribution, audience access and interpretation','发行渠道、受众范围与管理含义')
    sub('Distributor and age rating','发行商与影片年龄分级')
    body('A distributor may reuse layouts and portrait treatments across a slate, shaping H, C, G and F. Its booking relationships and marketing resources also affect launch reach (Elberse & Eliashberg, 2003). We add indicators for the 30 distributor labels with at least ten titles and pool the rest. H rises to +9.00% (Holm p = .0343**) and C is −8.41% (.0208**). F falls to +4.94% (.1264).','同一发行商可能沿用版式和人物处理方式，影响 H、C、G、F。其院线关系与宣传资源也影响首发覆盖（Elberse & Eliashberg, 2003）。对至少有十部影片的 30 个发行商标签分别建虚拟变量，其余归入参照组。H 为 +9.00%（Holm p = .0343**），C 为 −8.41%（.0208**），F 降为 +4.94%（.1264）。')
    body('Additional theaters may bring smaller gains once a film opens widely. With distributor indicators and a cubic function of log theater count, the joint opening p value moves to .0520*. Both H and C meet 10%. This variation makes the original M3 comparison a useful reference for the full set of checks.','广泛发行后，新增影院对应的票房增幅可能变化。加入发行商及对数影院数的二次、三次项后，首周末四项联合检验 p = .0520*，H 与 C 均在 10% 水平显著。各模型的显著性会随设定变化，完整比较以原 M3 为参照。')
    body('Age restrictions shape who can attend and may affect whether a campaign foregrounds a scene or an individual face (Schreiner et al., 2025). The later archive supplies PG, PG-13 or R for 276 of 288 films from 2019–2023. Adding rating indicators shifts H from +22.07% to +22.22% and C from −19.46% to −19.66%. The larger estimates already appear before rating adjustment.','年龄分级影响观影人群，也可能影响片方突出场景还是突出人物，进而改变细节布局和人脸呈现（Schreiner et al., 2025）。2019—2023 年的 288 部影片中有 276 部记录了 PG、PG-13 或 R。加入分级后，H 由 +22.07% 变为 +22.22%，C 由 −19.46% 变为 −19.66%。较大幅度的估计在加入分级之前就已出现。')
    sub('What the poster measures capture','指标能说明什么')
    body('Texture may make a face stand out against a smooth background, which could help viewers notice it at launch. Lighting can produce the same contrast without drawing attention. In the two-rater follow-up, F correlated −.220 with perceived face clarity on 40 posters. G tracked clarity more closely (ρ = .665, n = 50), though largest-face share alone reached .686. Adding largest-face share and edge density makes G imprecise for votes (Holm p = .2292).','人脸纹理对比可能使人物从平滑背景中凸显，便于观众在开画时注意到人物。光照也可能产生类似的纹理差异。两人补充验证中，F 与人脸突出程度的相关系数为 −.220（40 张）。G 的相关性较高（ρ = .665，50 张），但仅用最大人脸面积占比也达到 .686。加入最大人脸占比与边缘密度后，G 对投票的估计精度下降（Holm p = .2292）。')
    fig(5,'Figure E5. Remaining variation after adjustment for other predictors','图 E5　控制其他解释变量后的剩余差异',15.6)
    note('Each dot represents a film. Both axes remove the linear contributions of the other predictors. Wide dispersion limits forecasts for individual titles.','每个点代表一部影片。两轴均剔除其余解释变量的线性贡献。散点分布较宽，单部影片的预测存在较大不确定性。')
    sub('A test for the release team','发行团队可以怎样验证')
    body('For the same film, randomly rotate two layouts while holding the cast, title wording, placement budget and audience constant. Move the title away from the portrait in one version. Verify the change in H and C, then compare ticket purchases per impression during opening weekend.','同一部影片可在相同受众、演员素材、片名文案和投放预算下随机展示两版海报，其中一版拉开片名与人物的距离。先核对 H 和 C 的实际变化，再比较首周末每次曝光对应的购票率。')
    title('Sensitivity to Unobserved Confounding','附录　遗漏变量敏感性分析')
    body('Campaign spending and franchise recognition could influence both poster design and demand. Following Cinelli and Hazlett (2020), we use PySensemakr to ask how strongly an omitted variable would have to relate to both sides of each regression to erase the estimated association.','宣发投入和系列电影知名度可能影响海报设计与市场需求。依照 Cinelli 和 Hazlett（2020），我们用 PySensemakr 衡量遗漏因素与特征及结果的关联需要多强，才足以令现有估计归零。')
    eq(['|bias| = s √[uv / (1 − u)]'])
    body('Here u is the share of residual feature variance explained by the omitted variable after the other predictors. v is the corresponding share for the outcome after all M3 predictors. The scale s equals the conventional OLS standard error times √1,000. We apply bias in the direction that weakens the observed slope.','u 为控制其他变量后，遗漏因素对特征剩余方差的解释比例。v 为控制包括该特征在内的全部 M3 变量后，遗漏因素对结果剩余方差的解释比例。s 为常规 OLS 标准误乘以 √1,000。假设偏差朝削弱原估计的方向作用。')
    table=[]
    for r in load('sensitivity_summary').itertuples():
        a=load('sensitivity_curve')
        v=a[(a.outcome==r.outcome)&(a.feature==r.feature)]
        label=L('Gross','票房') if r.outcome==gross else L('Votes','投票')
        table.append([label+' · '+names[features.index(r.feature)],*[pct(v[v.strength==q].adjusted_pct.iloc[0]) for q in [0,.05,.1]],f'{100*r.rv_zero:.2f}%'])
    tab(L('Table E7. Equal-strength scenarios and the threshold for a zero estimate','表 E7　等强度情景与令点估计归零的阈值'),L(['Association','Observed','u = v = 5%','u = v = 10%','Zero threshold'],['对应关系','原估计','u = v = 5%','u = v = 10%','归零阈值']),table,[5.2,2.4,2.95,3.1,3.25],10.3)
    fig(6,'Figure E6. Adjusted percentage differences under adverse confounding','图 E6　不同遗漏因素强度下的百分比估计')
    note('The black contour marks zero. Its intersection with the diagonal gives the equal-strength threshold. Colors show the adjusted percentage difference.','黑色曲线代表估计值为零，与对角线的交点表示等强度归零阈值。颜色表示偏差调整后的百分比差异。')
    body('At 5% on both axes, compactness still corresponds to 3.91% lower opening gross and face gap to 2.89% more votes plus one. At 10%, both signs reverse. The thresholds describe how much confounding would erase the point estimates. Table E3 uses HC3 uncertainty and a separate multiplicity adjustment.','当两轴均为 5% 时，空间紧凑度对应的首周末票房仍低 3.91%，人脸面积差对应的投票数加 1 仍高 2.89%。两轴均为 10% 时，两项估计方向都发生逆转。归零阈值针对点估计。表 E3 的统计检验另用 HC3 标准误并进行多重检验校正。')
    body('At twice the budget benchmark, the adjusted estimates are −6.84% and +0.90%, respectively. At three times the benchmark they reach −5.97% and −2.68%. A factor related to film scale could more readily explain the voting association under these assumptions.','以预算为基准，假设遗漏因素在两侧的关联强度均为预算的两倍，两项估计分别为 −6.84% 和 +0.90%。增至三倍时，分别为 −5.97% 和 −2.68%。在这些假设下，与影片规模有关的因素更容易解释投票方面的关联。')
    note('We evaluate 1×, 2× and 3× the partial R² strengths of log budget and log prior credits separately. The prior-credit benchmark moves both estimates by less than one percentage point even at 3×.','对对数预算和主演履历两个基准分别取 1、2、3 倍的偏 R² 强度。即便达到主演履历基准的三倍，上述两项估计的变动也都小于 1 个百分点。')
    title('Estimation notes and references','估计方法与参考文献')
    body('M3 has 37 parameters including an intercept, 17 genre indicators and 11 year indicators (2012 reference). Each genre has at least ten observations inside and outside the category. Films may carry several genres. Runtime enters in minutes. We log the production budget and use ln(1 + lead credits), counting distinct films of at least 60 minutes with the same first-billed performer in the previous five calendar years.','M3 共 37 个参数，包括截距、17 个类型和 11 个年份虚拟变量（参照年为 2012 年）。每个类型组内与组外至少各有 10 部影片，允许多标签。片长以分钟计，制作预算取自然对数。主演履历按前五个自然年中同一演员排名第一、片长至少 60 分钟的不同影片数量计算，加 1 后取自然对数。')
    body('Two-sided t tests use HC3 standard errors with 1,000 residual degrees of freedom in M3. Joint tests use robust F statistics. Each set of four slopes has its own Holm adjustment. The specification checks and composition contrasts are exploratory. Feature variance inflation factors range from 1.12 to 1.99.','主回归使用 HC3 标准误和双侧 t 检验，残差自由度为 1,000。联合检验使用稳健 F 统计量。每组四项斜率分别做 Holm 校正。模型扩展和构图组合检验属于探索性分析。四个特征的方差膨胀因子为 1.12 至 1.99。')
    sub('Scope of the estimates','结论适用范围')
    body('The data combine Lock5Data opening records with TMDB metadata and artwork and IMDb title and voting files. Each title contributes one archived poster, which may differ from the creative seen at launch. Poster exposure, campaign spending and showtimes are unobserved. Expected demand can affect bookings and creative decisions, so the estimates describe conditional associations among comparable releases.','样本合并 Lock5Data 开画档案、TMDB 影片资料与海报以及 IMDb 片名与投票数据。每部电影仅取一张存档海报，可能与首映时实际投放版本不同。数据缺少海报曝光、宣发投入和排片场次。预期需求也会影响影院安排和海报选择，因此结果描述发行条件相近影片之间的条件关联。')
    sub('References','参考文献')
    refs=[
    ('Bruno, C., Erbetta, F., Rizzo, I., & Zanola, R. (2023). Time is money: Running time and efficient strategies in the movie industry. ','International Journal of Arts Management, 25','(2), 64–71.'),
    ('Cinelli, C., & Hazlett, C. (2020). Making sense of sensitivity: Extending omitted variable bias. ','Journal of the Royal Statistical Society: Series B (Statistical Methodology), 82','(1), 39–67. https://doi.org/10.1111/rssb.12348'),
    ('Elberse, A., & Eliashberg, J. (2003). Demand and supply dynamics for sequentially released products in international markets: The case of motion pictures. ','Marketing Science, 22','(3), 329–354. https://doi.org/10.1287/mksc.22.3.329.17740'),
    ('Ferriani, S., Cattani, G., & Baden-Fuller, C. (2009). The relational antecedents of project-entrepreneurship: Network centrality, team composition and project performance. ','Research Policy, 38','(10), 1545–1558. https://doi.org/10.1016/j.respol.2009.09.001'),
    ('Hofmann, J., Clement, M., Völckner, F., & Hennig-Thurau, T. (2017). Empirical generalizations on the impact of stars on the economic success of movies. ','International Journal of Research in Marketing, 34','(2), 442–461. https://doi.org/10.1016/j.ijresmar.2016.08.006'),
    ('Ivasic-Kos, M., Pobar, M., & Ipsic, I. (2014). Automatic movie posters classification into genres. ','ICT Innovations 2014 Conference Web Proceedings',', 319–328. https://proceedings.ictinnovations.org/2014/paper/359/automatic-movie-posters-classification-into-genres'),
    ('Liu, Y. (2006). Word of mouth for movies: Its dynamics and impact on box office revenue. ','Journal of Marketing, 70','(3), 74–89. https://doi.org/10.1509/jmkg.70.3.074'),
    ('Pieters, R., Wedel, M., & Batra, R. (2010). The stopping power of advertising: Measures and effects of visual complexity. ','Journal of Marketing, 74','(5), 48–60. https://doi.org/10.1509/jmkg.74.5.048'),
    ('Schreiner, T. F., Mandler, T., van Heerde, H. J., & Haiduk, C. (2025). Dynamics of pre-release consumer buzz: Driving communication, search, and participation for market performance. ','Journal of the Academy of Marketing Science, 53',', 1261–1281. https://doi.org/10.1007/s11747-024-01077-y')]
    for a,b,c in refs:
        p=doc.add_paragraph()
        fmt(p,4,0,12.1)
        p.paragraph_format.left_indent=Cm(.7)
        p.paragraph_format.first_line_indent=Cm(-.7)
        for v in [a,b,c]:font(p.add_run(v),10,False,v==b)
    doc.save(ROOT.parent/'deliverables'/L('Team6_E_EN.docx','Team6_E_CN.docx'))
for cn in [False,True]:
    make()
