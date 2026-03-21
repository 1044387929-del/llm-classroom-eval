<template>
  <div class="doc-page max-w-3xl mx-auto px-4 py-8" ref="mathRoot">
    <p class="mb-4 text-sm">
      <router-link to="/docs" class="text-blue-600 hover:underline">← 文档中心</router-link>
    </p>
    <header class="doc-header mb-8 pb-6 border-b-2 border-gray-200">
      <h1 class="text-2xl font-bold text-gray-900 mb-3">📚 基于 T-SEDA 的课堂讨论自动评价 — 说明与指标</h1>
      <p class="doc-lead text-gray-600 leading-relaxed">
        欢迎来到参考文档。这里会带你了解本系统背后的理论：我们用什么框架分析讨论、各项指标代表什么，以及它们如何帮助你理解自己的表现。你可以按顺序阅读，也可以随时跳转到感兴趣的章节。
      </p>
    </header>

    <section class="doc-section my-8">
      <h2 class="text-xl font-semibold text-gray-800 mb-4">🎯 1 为什么要做「讨论评价」？</h2>
      <p class="text-gray-600 mb-2">课堂讨论是促进深度学习的重要方式。为了更清晰地看到你在讨论中的参与和思考，本系统采用 <strong>T-SEDA</strong>（Teacher Scheme for Educational Dialogue Analysis）对课堂话语进行编码与分析。</p>
      <p class="text-gray-600 mb-2">T-SEDA 是一套面向课堂对话的分析框架，用来识别大家在互动中的表达、推理和协作行为。通过它，你可以更直观地了解自己在探究式讨论中的表现。</p>
    </section>

    <section class="doc-section my-8">
      <h2 class="text-xl font-semibold text-gray-800 mb-4">📖 2 T-SEDA 从哪来、看什么？</h2>
      <p class="text-gray-600 mb-2">T-SEDA 由剑桥大学教育研究团队提出，用来分析课堂对话里的思维建构过程。它把学习看作在社会互动中发生的知识建构，因此特别适合用来观察讨论质量。</p>
      <h3 class="text-lg font-medium text-gray-700 mt-4 mb-2">📚 2.1 可以延伸阅读的文献</h3>
      <p class="doc-refs p-4 bg-gray-100 rounded-lg text-gray-600 text-sm mb-4">
        Mercer, N., Warwick, P., Ahmed, A., & Bakker, A. (2019). <em>Reasoning in the classroom.</em> London: Routledge.<br>
        Warwick, P., Mercer, N., & Kershner, R. (2020). The Teacher Scheme for Educational Dialogue Analysis (T-SEDA): Developing a research-based observation tool. <em>Cambridge Journal of Education.</em>
      </p>
      <h3 class="text-lg font-medium text-gray-700 mt-4 mb-2">🏷️ 2.2 系统里用到的 10 类编码</h3>
      <p class="text-gray-600 mb-4">下面这张表列出了本系统使用的 10 类对话编码。你可以把它当作「行为标签」：每一条发言会被归到其中一类（或暂无编码），从而用来计算后面的各项指标。</p>
      <div class="formula doc-formula my-4 p-4 bg-blue-50 border-l-4 border-blue-500 rounded-r-lg text-center overflow-x-auto">
        \[ \mathcal{C} = \{ E, B, IB, CH, IRE, R, CA, C, RD, G \} \]
      </div>
      <div class="overflow-x-auto rounded-lg border border-gray-200 mb-4">
        <table class="min-w-full text-sm doc-table">
          <thead class="bg-gray-50">
            <tr><th class="px-4 py-2 text-left">符号</th><th class="px-4 py-2 text-left">名称</th><th class="px-4 py-2 text-left">简要说明</th></tr>
          </thead>
          <tbody class="divide-y divide-gray-200">
            <tr><td class="px-4 py-2">E</td><td>表达想法</td><td>提出新观点或意见</td></tr>
            <tr><td class="px-4 py-2">B</td><td>补充建构</td><td>在已有想法上发展</td></tr>
            <tr><td class="px-4 py-2">IB</td><td>邀请建构</td><td>邀请他人补充想法</td></tr>
            <tr><td class="px-4 py-2">CH</td><td>质疑</td><td>挑战他人观点</td></tr>
            <tr><td class="px-4 py-2">IRE</td><td>邀请推理</td><td>要求解释原因</td></tr>
            <tr><td class="px-4 py-2">R</td><td>推理论证</td><td>给出推理过程</td></tr>
            <tr><td class="px-4 py-2">CA</td><td>协调整合</td><td>整合多种观点</td></tr>
            <tr><td class="px-4 py-2">C</td><td>知识联系</td><td>联系已有知识</td></tr>
            <tr><td class="px-4 py-2">RD</td><td>反思</td><td>评价讨论过程</td></tr>
            <tr><td class="px-4 py-2">G</td><td>引导</td><td>引导讨论方向</td></tr>
          </tbody>
        </table>
      </div>
    </section>

    <section class="doc-section my-8">
      <h2 class="text-xl font-semibold text-gray-800 mb-4">🗣️ 3 表层参与：谁在说、说多少？</h2>
      <p class="text-gray-600 mb-2">这一部分关心的是「发言量」：谁说了多少次、说了多久、说得快还是慢。这些是后续认知指标的基础。下面用到的符号约定如下。</p>
      <p class="text-gray-600 mb-2">设小组共有 \(N\) 名学生，整场讨论共有 \(T\) 条发言：</p>
      <div class="formula doc-formula my-4 p-4 bg-blue-50 border-l-4 border-blue-500 rounded-r-lg text-center">\[ T = \sum_{i=1}^{N} T_i \]</div>
      <p class="text-gray-600 mb-4">其中 \(T_i\) 表示学生 \(i\) 的发言次数。</p>
      <h3 class="text-lg font-medium text-gray-700 mb-2">📊 3.1 发言频率比例</h3>
      <p class="text-gray-600 mb-2">你在总发言次数里占了多少比例？这个比例就是发言频率比，数值越高说明你「开口次数」越多。</p>
      <div class="formula doc-formula my-2 p-4 bg-blue-50 border-l-4 border-blue-500 rounded-r-lg text-center">\[ F_i = \frac{T_i}{T} \]</div>
      <h3 class="text-lg font-medium text-gray-700 mt-4 mb-2">⏱️ 3.2 发言总时长</h3>
      <p class="text-gray-600 mb-2">把你每一次发言的时长加起来，就得到你的发言总时长：</p>
      <div class="formula doc-formula my-2 p-4 bg-blue-50 border-l-4 border-blue-500 rounded-r-lg text-center">\[ D_i = \sum_{j=1}^{T_i} d_{ij} \]</div>
      <p class="text-gray-600 mb-2">其中 \(d_{ij}\) 表示学生 \(i\) 的第 \(j\) 次发言时长。</p>
      <h3 class="text-lg font-medium text-gray-700 mt-4 mb-2">⏳ 3.3 平均发言时长</h3>
      <p class="text-gray-600 mb-2">平均每次发言说了多久：</p>
      <div class="formula doc-formula my-2 p-4 bg-blue-50 border-l-4 border-blue-500 rounded-r-lg text-center">\[ \bar{d}_i = \frac{D_i}{T_i} \]</div>
      <h3 class="text-lg font-medium text-gray-700 mt-4 mb-2">🚀 3.4 语速</h3>
      <p class="text-gray-600 mb-2">语速用「字数 ÷ 时长」表示（字/秒），反映说话的快慢。</p>
      <div class="formula doc-formula my-2 p-4 bg-blue-50 border-l-4 border-blue-500 rounded-r-lg text-center">\[ SR_i = \frac{W_i}{D_i} \]</div>
      <p class="text-gray-600 mb-2">其中 \(W_i\) 为学生 \(i\) 的总字符数。</p>
    </section>

    <section class="doc-section my-8">
      <h2 class="text-xl font-semibold text-gray-800 mb-4">🧠 4 认知指标：你的讨论「思维含量」</h2>
      <p class="text-gray-600 mb-2">在 10 类编码的基础上，系统会算出一组认知相关指标，用来刻画你在讨论中的表达、推理和协作程度。先约定符号：用 \(n_k^{(i)}\) 表示学生 \(i\) 的第 \(k\) 类编码次数，总编码数为：</p>
      <div class="formula doc-formula my-2 p-4 bg-blue-50 border-l-4 border-blue-500 rounded-r-lg text-center">\[ N_i = \sum_{k=1}^{10} n_k^{(i)} \]</div>
      <h3 class="text-lg font-medium text-gray-700 mt-4 mb-2">💬 4.1 基础表达比例 (BE)</h3>
      <div class="formula doc-formula my-2 p-4 bg-blue-50 border-l-4 border-blue-500 rounded-r-lg text-center">\[ BE_i = \frac{n_E^{(i)}}{N_i} \]</div>
      <h3 class="text-lg font-medium text-gray-700 mt-4 mb-2">📐 4.2 认知深度指数 (CDI)</h3>
      <p class="text-gray-600 mb-2">反映「表达 + 质疑 + 建构 + 协调」这几类行为在你所有编码里占的比例，越高通常表示认知参与越深。</p>
      <div class="formula doc-formula my-2 p-4 bg-blue-50 border-l-4 border-blue-500 rounded-r-lg text-center">\[ CDI_i = \frac{ n_R^{(i)} + n_{CH}^{(i)} + n_B^{(i)} + n_{CA}^{(i)} }{ N_i } \]</div>
      <h3 class="text-lg font-medium text-gray-700 mt-4 mb-2">🔍 4.3 探究驱动指数 (IDI)</h3>
      <p class="text-gray-600 mb-2">与「邀请推理」「邀请建构」相关，体现你推动探究的程度。</p>
      <div class="formula doc-formula my-2 p-4 bg-blue-50 border-l-4 border-blue-500 rounded-r-lg text-center">\[ IDI_i = \frac{ n_{IRE}^{(i)} + n_{IB}^{(i)} }{ N_i } \]</div>
      <h3 class="text-lg font-medium text-gray-700 mt-4 mb-2">🪞 4.4 元认知指数 (MDI)</h3>
      <p class="text-gray-600 mb-2">由反思类编码 (RD) 占比表示。</p>
      <div class="formula doc-formula my-2 p-4 bg-blue-50 border-l-4 border-blue-500 rounded-r-lg text-center">\[ MDI_i = \frac{ n_{RD}^{(i)} }{ N_i } \]</div>
      <h3 class="text-lg font-medium text-gray-700 mt-4 mb-2">🔗 4.5 知识联系指数 (KCI)</h3>
      <p class="text-gray-600 mb-2">联系已有知识 (C) 的占比。</p>
      <div class="formula doc-formula my-2 p-4 bg-blue-50 border-l-4 border-blue-500 rounded-r-lg text-center">\[ KCI_i = \frac{ n_C^{(i)} }{ N_i } \]</div>
      <h3 class="text-lg font-medium text-gray-700 mt-4 mb-2">🤝 4.6 协作建构指数 (CCI)</h3>
      <p class="text-gray-600 mb-2">补充、协调、邀请建构三类一起看，反映协作建构的参与度。</p>
      <div class="formula doc-formula my-2 p-4 bg-blue-50 border-l-4 border-blue-500 rounded-r-lg text-center">\[ CCI_i = \frac{ n_B^{(i)} + n_{CA}^{(i)} + n_{IB}^{(i)} }{ N_i } \]</div>
    </section>

    <section class="doc-section my-8">
      <h2 class="text-xl font-semibold text-gray-800 mb-4">📉 5 信息熵：行为有多「多样」？</h2>
      <p class="text-gray-600 mb-2">熵用来刻画你的对话行为有多丰富：类型越均衡，熵越高；只集中在少数几类时，熵会较低。</p>
      <h3 class="text-lg font-medium text-gray-700 mt-4 mb-2">📊 5.1 个体熵</h3>
      <div class="formula doc-formula my-2 p-4 bg-blue-50 border-l-4 border-blue-500 rounded-r-lg text-center">\[ H_i = -\sum_{k=1}^{10} p_k^{(i)} \log p_k^{(i)} \]</div>
      <p class="text-gray-600 mb-2">其中 \(p_k^{(i)} = n_k^{(i)} / N_i\)。</p>
      <h3 class="text-lg font-medium text-gray-700 mt-4 mb-2">👥 5.2 小组熵</h3>
      <p class="text-gray-600 mb-2">小组层面同样可以算一个熵，用小组的总编码数 \(N_G\) 和各类次数 \(n_k^{(G)}\)：</p>
      <div class="formula doc-formula my-2 p-4 bg-blue-50 border-l-4 border-blue-500 rounded-r-lg text-center">\[ H_G = -\sum_{k=1}^{10} p_k^{(G)} \log p_k^{(G)} \]</div>
      <p class="text-gray-600 mb-2">其中 \(p_k^{(G)} = n_k^{(G)} / N_G\)。</p>
      <h3 class="text-lg font-medium text-gray-700 mt-4 mb-2">📏 5.3 归一化熵</h3>
      <p class="text-gray-600 mb-2">把熵除以 \(\log 10\) 后，数值会落在 0 到 1 之间，方便和别的指标一起看。</p>
      <div class="formula doc-formula my-2 p-4 bg-blue-50 border-l-4 border-blue-500 rounded-r-lg text-center">\[ H_i^{*} = \frac{H_i}{\log 10}, \quad 0 \le H_i^{*} \le 1 \]</div>
    </section>

    <section class="doc-section my-8">
      <h2 class="text-xl font-semibold text-gray-800 mb-4">⚙️ 6 系统是怎么给出评价的？</h2>
      <p class="text-gray-600 mb-2">你可以把整个流程理解为下面几步，这样在看报告时会更有数：</p>
      <ol class="list-decimal list-inside text-gray-600 space-y-1 ml-2">
        <li>🎤 语音识别得到文本</li>
        <li>✂️ 文本分句，得到一条条发言单元</li>
        <li>🤖 用 LLM 对每条发言做 T-SEDA 编码</li>
        <li>📊 统计各类编码频率</li>
        <li>🧮 计算上述认知指标（CDI、IDI、MDI、KCI、CCI、BE 等）</li>
        <li>📉 计算熵指标</li>
        <li>📄 生成你在讨论详情页里看到的评价报告</li>
      </ol>
    </section>

    <section class="doc-section my-8 doc-refs">
      <h2 class="text-xl font-semibold text-gray-800 mb-4">📚 7 参考文献</h2>
      <p class="text-gray-600 mb-2">Mercer, N., Warwick, P., Ahmed, A., & Bakker, A. (2019). <em>Reasoning in the classroom.</em> Routledge.</p>
      <p class="text-gray-600 mb-2">Warwick, P., Mercer, N., & Kershner, R. (2020). The Teacher Scheme for Educational Dialogue Analysis (T-SEDA): Developing a research-based observation tool. <em>Cambridge Journal of Education.</em></p>
      <p class="text-gray-600 mb-2">Shannon, C. E. (1948). A Mathematical Theory of Communication. <em>Bell System Technical Journal.</em></p>
    </section>

    <footer class="doc-footer mt-10 pt-6 border-t border-gray-200 flex flex-wrap gap-3">
      <router-link to="/docs" class="inline-block px-5 py-2.5 rounded-lg bg-slate-100 text-slate-800 font-medium hover:bg-slate-200">
        文档中心
      </router-link>
      <router-link to="/" class="inline-block px-6 py-3 rounded-lg btn-primary">
        返回工作台
      </router-link>
    </footer>
  </div>
</template>

<script>
export default {
  name: 'ReferenceDocs',
  mounted() {
    this.typesetMath()
  },
  updated() {
    this.typesetMath()
  },
  methods: {
    typesetMath() {
      const el = this.$refs.mathRoot
      if (el && window.MathJax && window.MathJax.typesetPromise) {
        window.MathJax.typesetPromise([el]).catch(() => {})
      }
    }
  }
}
</script>
