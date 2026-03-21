<template>
  <div class="docs-privacy-legal max-w-3xl mx-auto px-4 py-8">
    <p class="mb-4 text-sm">
      <router-link to="/docs" class="text-blue-600 hover:underline">← 文档中心</router-link>
    </p>
    <header class="mb-6 pb-4 border-b border-slate-200">
      <h1 class="text-2xl font-bold text-slate-900 mb-2">隐私保护措施与违规后果</h1>
      <p class="text-slate-600 text-sm leading-relaxed">
        以下为隐私协议全文及与个人信息、数据安全相关的法律依据与责任说明（教学场景参考，不构成正式法律意见；具体争议请咨询专业律师或有权机关）。
      </p>
    </header>

    <div class="docs-privacy-legal__embed">
      <PrivacyContent />
    </div>

    <section class="doc-section my-10 pt-8 border-t-2 border-slate-200">
      <h2 class="text-xl font-semibold text-gray-800 mb-4">法律依据（节选与指向）</h2>
      <p class="text-gray-600 mb-4 text-sm">
        在我国法域内处理师生个人信息与教学数据，通常需关注但不限于以下法律规范（条文号供检索，实施中请以现行有效文本为准）：
      </p>
      <ul class="list-disc list-inside text-gray-600 space-y-3 ml-1 text-sm leading-relaxed">
        <li>
          <strong>《中华人民共和国个人信息保护法》</strong>：确立处理个人信息的原则、告知同意、敏感个人信息、跨境提供、个人权利以及违法处理活动的法律责任等（例如第六章「履行个人信息保护职责的部门」及第七章「法律责任」中的行政处罚规定）。
        </li>
        <li>
          <strong>《中华人民共和国网络安全法》</strong>：网络运营者的安全保护义务、个人信息规则、关键信息基础设施、以及违反义务的罚则等（第四章「网络信息安全」、第六章「法律责任」）。
        </li>
        <li>
          <strong>《中华人民共和国数据安全法》</strong>：数据分类分级、重要数据出境、数据处理活动安全与违法责任等。
        </li>
        <li>
          <strong>《中华人民共和国民法典》</strong>：人格权编中关于隐私权与个人信息保护的规定（如第一千零三十二条至第一千零三十九条），以及侵权责任的一般规则。
        </li>
        <li>
          <strong>《中华人民共和国刑法》</strong>：与非法获取、出售或提供公民个人信息等行为相关的罪名及量刑（如第二百五十三条之一「侵犯公民个人信息罪」等，以司法解释与具体案情认定为准）。
        </li>
        <li>
          <strong>教育领域与校内规章</strong>：学校或教育行政部门制定的学生管理、教师职业道德、信息系统使用等规定；违反者还可能承担校纪校规处分或人事处理。
        </li>
      </ul>
    </section>

    <section class="doc-section my-8">
      <h2 class="text-xl font-semibold text-gray-800 mb-4">违规可能带来的后果（说明性列举）</h2>
      <p class="text-gray-600 mb-4 text-sm">
        实际后果依行为性质、情节、主体（教师/学生/单位）及执法或司法认定而异，下述仅为常见类型提示：
      </p>
      <ul class="list-disc list-inside text-gray-600 space-y-3 ml-1 text-sm leading-relaxed">
        <li><strong>民事责任</strong>：侵害隐私权、个人信息权益或名誉权等，可能承担停止侵害、赔礼道歉、赔偿损失等责任。</li>
        <li><strong>行政责任</strong>：违法处理个人信息或未尽网络安全、数据安全义务，可能被警告、没收违法所得、罚款、责令暂停相关业务、停业整顿、吊销业务许可或营业执照等（由有权机关依法决定）。</li>
        <li><strong>刑事责任</strong>：非法获取、出售或提供公民个人信息，情节严重或情节特别严重的，可能构成刑法中的相关犯罪，依法追究刑事责任。</li>
        <li><strong>校内纪律</strong>：违反校规校纪或教师职业道德的，可能受到警告直至解聘、开除学籍等处理。</li>
      </ul>
      <p class="text-gray-500 mt-6 text-xs leading-relaxed border-l-4 border-amber-200 pl-3">
        提示：本系统内展示的义务条款与上述法律依据旨在帮助用户理解风险；不构成法律意见。如有具体纠纷，请向学校管理部门、网信部门、公安机关或司法机关寻求专业帮助。
      </p>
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
import PrivacyContent from '@/components/PrivacyContent.vue'

export default {
  name: 'DocsPrivacyLegal',
  components: { PrivacyContent }
}
</script>

<style scoped>
.docs-privacy-legal__embed :deep(.doc-page) {
  max-width: none;
  padding-left: 0;
  padding-right: 0;
  padding-top: 0;
}
.doc-section :deep(h2) {
  font-size: 1.25rem;
  font-weight: 600;
  color: #1e293b;
}
</style>
