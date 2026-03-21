<template>
  <div class="doc-page max-w-3xl mx-auto px-4 py-8">
    <p class="mb-4 text-sm">
      <router-link to="/docs" class="text-blue-600 hover:underline">← 文档中心</router-link>
    </p>
    <header class="doc-header mb-8 pb-6 border-b-2 border-gray-200">
      <h1 class="text-2xl font-bold text-gray-900 mb-3">网站使用指南（教师 / 学生）</h1>
      <p class="doc-lead text-gray-600 leading-relaxed">
        本页说明咖缪智能课堂讨论平台的主要入口与常见操作。实际菜单以您账号权限为准。
      </p>
    </header>

    <section class="doc-section my-8">
      <h2 class="text-xl font-semibold text-gray-800 mb-4">一、顶部导航</h2>
      <ul class="list-disc list-inside text-gray-600 space-y-2 ml-1">
        <li><strong>工作台</strong>：首页，含欢迎区、常用入口与产品动态。</li>
        <li><strong>流水线</strong>：上传录音、查看批量处理任务；部分环境提供实时转写（深层）。</li>
        <li><strong>文档</strong>：进入文档中心（T-SEDA 说明、本指南、隐私与法律）。</li>
        <li><strong>浏览记录</strong>：最近查看过的讨论，便于回溯。</li>
        <li>右侧为<strong>个人资料</strong>与<strong>退出</strong>。</li>
      </ul>
    </section>

    <section class="doc-section my-8">
      <h2 class="text-xl font-semibold text-gray-800 mb-4">二、教师常用</h2>
      <ul class="list-disc list-inside text-gray-600 space-y-2 ml-1">
        <li><strong>我相关的讨论</strong>：管理所教班级下的讨论与评价。</li>
        <li><strong>智能对话</strong>：检索讨论内容并与助手对话（具体能力以部署为准）。</li>
        <li><strong>全部讨论</strong>：其他教师相关班级讨论，一般为<strong>只读</strong>，请勿越权使用。</li>
        <li><strong>账号与资料</strong>：头像、显示名、密码等。</li>
      </ul>
      <p class="text-gray-600 mt-4 text-sm">
        评价指标与编码含义见文档中心中的「T-SEDA 说明与指标」。
      </p>
    </section>

    <section class="doc-section my-8">
      <h2 class="text-xl font-semibold text-gray-800 mb-4">三、学生常用</h2>
      <ul class="list-disc list-inside text-gray-600 space-y-2 ml-1">
        <li><strong>我参与的讨论</strong>：查看本人所在小组的讨论与评价结果。</li>
        <li><strong>上传声纹</strong>：按课程要求上传声纹样本，用于说话人区分（若功能开启）。</li>
        <li><strong>流水线任务</strong>：提交录音等进行自动处理的任务列表。</li>
        <li><strong>实时转写</strong>：若学校开通，可用于边说边录、边转写场景。</li>
        <li><strong>个人资料</strong>：维护头像与密码等。</li>
      </ul>
    </section>

    <section class="doc-section my-8">
      <h2 class="text-xl font-semibold text-gray-800 mb-4">四、安全与合规提示</h2>
      <p class="text-gray-600 mb-2">
        请妥善保管账号密码，勿将账号借予他人；勿截图、传播他人发言或评价数据至未经授权的渠道。
      </p>
      <p class="text-gray-600 text-sm">
        详细义务与法律依据见文档中心「隐私保护措施与违规后果」。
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
export default { name: 'DocsWebsiteGuide' }
</script>
