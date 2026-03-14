<template>
  <div class="doc-page doc-content" ref="mathRoot">
    <header class="doc-header">
      <h1>📚 基于 T-SEDA 的课堂讨论自动评价 — 说明与指标</h1>
      <p class="doc-lead">欢迎来到参考文档。这里会带你了解本系统背后的理论：我们用什么框架分析讨论、各项指标代表什么，以及它们如何帮助你理解自己的表现。你可以按顺序阅读，也可以随时跳转到感兴趣的章节。</p>
    </header>

    <section class="doc-section">
      <h2>🎯 1 为什么要做「讨论评价」？</h2>
      <p>课堂讨论是促进深度学习的重要方式。为了更清晰地看到你在讨论中的参与和思考，本系统采用 <strong>T-SEDA</strong>（Teacher Scheme for Educational Dialogue Analysis）对课堂话语进行编码与分析。</p>
      <p>T-SEDA 是一套面向课堂对话的分析框架，用来识别大家在互动中的表达、推理和协作行为。通过它，你可以更直观地了解自己在探究式讨论中的表现。</p>
    </section>

    <section class="doc-section">
      <h2>📖 2 T-SEDA 从哪来、看什么？</h2>
      <p>T-SEDA 由剑桥大学教育研究团队提出，用来分析课堂对话里的思维建构过程。它把学习看作在社会互动中发生的知识建构，因此特别适合用来观察讨论质量。</p>
      <h3>📚 2.1 可以延伸阅读的文献</h3>
      <p class="doc-refs" style="margin-top:8px;padding:12px;background:#f1f5f9;border-radius:8px;">
        Mercer, N., Warwick, P., Ahmed, A., & Bakker, A. (2019). <em>Reasoning in the classroom.</em> London: Routledge.<br>
        Warwick, P., Mercer, N., & Kershner, R. (2020). The Teacher Scheme for Educational Dialogue Analysis (T-SEDA): Developing a research-based observation tool. <em>Cambridge Journal of Education.</em>
      </p>
      <h3>🏷️ 2.2 系统里用到的 10 类编码</h3>
      <p>下面这张表列出了本系统使用的 10 类对话编码。你可以把它当作「行为标签」：每一条发言会被归到其中一类（或暂无编码），从而用来计算后面的各项指标。</p>
      <div class="formula doc-formula">\[ \mathcal{C} = \{ E, B, IB, CH, IRE, R, CA, C, RD, G \} \]</div>
      <div class="doc-table-wrap">
        <table class="doc-table">
          <thead>
            <tr><th>符号</th><th>名称</th><th>简要说明</th></tr>
          </thead>
          <tbody>
            <tr><td>E</td><td>表达想法</td><td>提出新观点或意见</td></tr>
            <tr><td>B</td><td>补充建构</td><td>在已有想法上发展</td></tr>
            <tr><td>IB</td><td>邀请建构</td><td>邀请他人补充想法</td></tr>
            <tr><td>CH</td><td>质疑</td><td>挑战他人观点</td></tr>
            <tr><td>IRE</td><td>邀请推理</td><td>要求解释原因</td></tr>
            <tr><td>R</td><td>推理论证</td><td>给出推理过程</td></tr>
            <tr><td>CA</td><td>协调整合</td><td>整合多种观点</td></tr>
            <tr><td>C</td><td>知识联系</td><td>联系已有知识</td></tr>
            <tr><td>RD</td><td>反思</td><td>评价讨论过程</td></tr>
            <tr><td>G</td><td>引导</td><td>引导讨论方向</td></tr>
          </tbody>
        </table>
      </div>
    </section>

    <section class="doc-section">
      <h2>🗣️ 3 表层参与：谁在说、说多少？</h2>
      <p>这一部分关心的是「发言量」：谁说了多少次、说了多久、说得快还是慢。这些是后续认知指标的基础。下面用到的符号约定如下。</p>
      <p>设小组共有 \(N\) 名学生，整场讨论共有 \(T\) 条发言：</p>
      <div class="formula doc-formula">\[ T = \sum_{i=1}^{N} T_i \]</div>
      <p>其中 \(T_i\) 表示学生 \(i\) 的发言次数。</p>
      <h3>📊 3.1 发言频率比例</h3>
      <p>你在总发言次数里占了多少比例？这个比例就是发言频率比，数值越高说明你「开口次数」越多。</p>
      <div class="formula doc-formula">\[ F_i = \frac{T_i}{T} \]</div>
      <h3>⏱️ 3.2 发言总时长</h3>
      <p>把你每一次发言的时长加起来，就得到你的发言总时长：</p>
      <div class="formula doc-formula">\[ D_i = \sum_{j=1}^{T_i} d_{ij} \]</div>
      <p>其中 \(d_{ij}\) 表示学生 \(i\) 的第 \(j\) 次发言时长。</p>
      <h3>⏳ 3.3 平均发言时长</h3>
      <p>平均每次发言说了多久：</p>
      <div class="formula doc-formula">\[ \bar{d}_i = \frac{D_i}{T_i} \]</div>
      <h3>🚀 3.4 语速</h3>
      <p>语速用「字数 ÷ 时长」表示（字/秒），反映说话的快慢。</p>
      <div class="formula doc-formula">\[ SR_i = \frac{W_i}{D_i} \]</div>
      <p>其中 \(W_i\) 为学生 \(i\) 的总字符数。</p>
    </section>

    <section class="doc-section">
      <h2>🧠 4 认知指标：你的讨论「思维含量」</h2>
      <p>在 10 类编码的基础上，系统会算出一组认知相关指标，用来刻画你在讨论中的表达、推理和协作程度。先约定符号：用 \(n_k^{(i)}\) 表示学生 \(i\) 的第 \(k\) 类编码次数，总编码数为：</p>
      <div class="formula doc-formula">\[ N_i = \sum_{k=1}^{10} n_k^{(i)} \]</div>
      <h3>💬 4.1 基础表达比例 (BE)</h3>
      <div class="formula doc-formula">\[ BE_i = \frac{n_E^{(i)}}{N_i} \]</div>
      <h3>📐 4.2 认知深度指数 (CDI)</h3>
      <p>反映「表达 + 质疑 + 建构 + 协调」这几类行为在你所有编码里占的比例，越高通常表示认知参与越深。</p>
      <div class="formula doc-formula">\[ CDI_i = \frac{ n_R^{(i)} + n_{CH}^{(i)} + n_B^{(i)} + n_{CA}^{(i)} }{ N_i } \]</div>
      <h3>🔍 4.3 探究驱动指数 (IDI)</h3>
      <p>与「邀请推理」「邀请建构」相关，体现你推动探究的程度。</p>
      <div class="formula doc-formula">\[ IDI_i = \frac{ n_{IRE}^{(i)} + n_{IB}^{(i)} }{ N_i } \]</div>
      <h3>🪞 4.4 元认知指数 (MDI)</h3>
      <p>由反思类编码 (RD) 占比表示。</p>
      <div class="formula doc-formula">\[ MDI_i = \frac{ n_{RD}^{(i)} }{ N_i } \]</div>
      <h3>🔗 4.5 知识联系指数 (KCI)</h3>
      <p>联系已有知识 (C) 的占比。</p>
      <div class="formula doc-formula">\[ KCI_i = \frac{ n_C^{(i)} }{ N_i } \]</div>
      <h3>🤝 4.6 协作建构指数 (CCI)</h3>
      <p>补充、协调、邀请建构三类一起看，反映协作建构的参与度。</p>
      <div class="formula doc-formula">\[ CCI_i = \frac{ n_B^{(i)} + n_{CA}^{(i)} + n_{IB}^{(i)} }{ N_i } \]</div>
    </section>

    <section class="doc-section">
      <h2>📉 5 信息熵：行为有多「多样」？</h2>
      <p>熵用来刻画你的对话行为有多丰富：类型越均衡，熵越高；只集中在少数几类时，熵会较低。</p>
      <h3>📊 5.1 个体熵</h3>
      <div class="formula doc-formula">\[ H_i = -\sum_{k=1}^{10} p_k^{(i)} \log p_k^{(i)} \]</div>
      <p>其中 \(p_k^{(i)} = n_k^{(i)} / N_i\)。</p>
      <h3>👥 5.2 小组熵</h3>
      <p>小组层面同样可以算一个熵，用小组的总编码数 \(N_G\) 和各类次数 \(n_k^{(G)}\)：</p>
      <div class="formula doc-formula">\[ H_G = -\sum_{k=1}^{10} p_k^{(G)} \log p_k^{(G)} \]</div>
      <p>其中 \(p_k^{(G)} = n_k^{(G)} / N_G\)。</p>
      <h3>📏 5.3 归一化熵</h3>
      <p>把熵除以 \(\log 10\) 后，数值会落在 0 到 1 之间，方便和别的指标一起看。</p>
      <div class="formula doc-formula">\[ H_i^{*} = \frac{H_i}{\log 10}, \quad 0 \le H_i^{*} \le 1 \]</div>
    </section>

    <section class="doc-section">
      <h2>⚙️ 6 系统是怎么给出评价的？</h2>
      <p>你可以把整个流程理解为下面几步，这样在看报告时会更有数：</p>
      <ol style="margin:12px 0 20px 1.5em; padding:0; color:#475569; line-height:1.8;">
        <li>🎤 语音识别得到文本</li>
        <li>✂️ 文本分句，得到一条条发言单元</li>
        <li>🤖 用 LLM 对每条发言做 T-SEDA 编码</li>
        <li>📊 统计各类编码频率</li>
        <li>🧮 计算上述认知指标（CDI、IDI、MDI、KCI、CCI、BE 等）</li>
        <li>📉 计算熵指标</li>
        <li>📄 生成你在讨论详情页里看到的评价报告</li>
      </ol>
    </section>

    <section class="doc-section doc-refs">
      <h2>📚 7 参考文献</h2>
      <p>Mercer, N., Warwick, P., Ahmed, A., & Bakker, A. (2019). <em>Reasoning in the classroom.</em> Routledge.</p>
      <p>Warwick, P., Mercer, N., & Kershner, R. (2020). The Teacher Scheme for Educational Dialogue Analysis (T-SEDA): Developing a research-based observation tool. <em>Cambridge Journal of Education.</em></p>
      <p>Shannon, C. E. (1948). A Mathematical Theory of Communication. <em>Bell System Technical Journal.</em></p>
    </section>

    <footer class="doc-footer">
      <router-link to="/" class="btn-back">🔙 返回首页</router-link>
    </footer>
  </div>
</template>

<script>
export default { name: 'DocsContent' }
</script>

<style scoped>
.doc-page { max-width: 780px; margin: 0 auto; padding: 32px 24px 48px; }
.doc-header { margin-bottom: 32px; padding-bottom: 24px; border-bottom: 2px solid #e2e8f0; }
.doc-header h1 { font-size: 1.5rem; font-weight: 700; color: #0f172a; margin: 0 0 12px; line-height: 1.3; }
.doc-header .doc-lead { font-size: 1rem; color: #475569; line-height: 1.7; margin: 0; }
.doc-section { margin: 36px 0; }
.doc-section h2 { font-size: 1.25rem; font-weight: 600; color: #1e293b; margin: 0 0 16px; padding: 8px 0; border-bottom: 1px solid #e2e8f0; }
.doc-section h3 { font-size: 1.1rem; font-weight: 600; color: #334155; margin: 24px 0 12px; }
.doc-section p { font-size: 0.9375rem; color: #475569; line-height: 1.75; margin: 0 0 14px; }
.doc-section ul, .doc-section ol { margin: 12px 0 20px 1.25em; padding: 0; color: #475569; line-height: 1.7; }
.doc-section li { margin-bottom: 6px; }
.formula.doc-formula { background: #f8fafc; border-left: 4px solid #3b82f6; padding: 14px 18px; margin: 16px 0; border-radius: 0 8px 8px 0; overflow-x: auto; text-align: center; }
.doc-table-wrap { overflow-x: auto; margin: 20px 0; border-radius: 10px; border: 1px solid #e2e8f0; box-shadow: 0 1px 3px rgba(0,0,0,0.05); }
.doc-table { width: 100%; border-collapse: collapse; font-size: 0.875rem; }
.doc-table th, .doc-table td { padding: 12px 14px; text-align: left; border-bottom: 1px solid #e2e8f0; }
.doc-table th { background: #f1f5f9; font-weight: 600; color: #334155; }
.doc-table tr:last-child td { border-bottom: none; }
.doc-refs p { margin: 0 0 10px; }
.doc-footer { margin-top: 40px; padding-top: 24px; border-top: 1px solid #e2e8f0; }
.doc-footer .btn-back { display: inline-block; padding: 10px 24px; background: #3b82f6; color: #fff; font-size: 14px; border-radius: 8px; text-decoration: none; transition: background 0.2s; }
.doc-footer .btn-back:hover { background: #2563eb; }
.docs-drawer-body .doc-page { max-width: 100%; padding: 20px 16px 32px; }
</style>
