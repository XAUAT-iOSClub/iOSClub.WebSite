<template>
  <!-- 页面容器：Apple 风格浅灰背景，暗黑模式深色背景 -->
  <div class="admin-page article-editor-page min-h-screen bg-[#f5f5f7] dark:bg-black transition-colors duration-300 p-4 sm:p-6 lg:p-8 font-sans">

    <!-- Markdown 文件导入入口；实际导入模式在读取文件后选择。 -->
    <input
        ref="fileInput"
        type="file"
        accept=".md,text/markdown,text/plain"
        class="hidden"
        @change="handleMarkdownFileChange"
    />

    <n-modal v-model:show="showImportModeModal" preset="dialog" title="导入 Markdown" :mask-closable="false">
      <div class="space-y-2 text-sm text-gray-600 dark:text-gray-300">
        <p>已读取文件「{{ pendingFileName }}」，请选择导入方式。</p>
        <p class="text-xs text-gray-400 dark:text-gray-500">覆盖会替换当前正文，续写会将文件内容追加到当前正文末尾。</p>
      </div>
      <template #action>
        <div class="flex w-full justify-end gap-2">
          <n-button @click="cancelMarkdownImport">取消</n-button>
          <n-button type="info" @click="applyMarkdownImport('append')">续写</n-button>
          <n-button type="primary" @click="applyMarkdownImport('overwrite')">覆盖</n-button>
        </div>
      </template>
    </n-modal>

    <div class="editor-taskbar">
      <button class="editor-secondary" @click="goBack">‹ 返回文章库</button>
      <div class="editor-modes" aria-label="工作区视图"><button v-for="mode in editorModes" :key="mode.value" :aria-pressed="editorMode === mode.value" @click="editorMode = mode.value">{{ mode.label }}</button></div>
      <span class="editor-save-status" role="status">{{ saving ? '保存中…' : saveFailed ? '保存失败，请重试' : isDirty ? '有未保存的更改' : '所有更改已保存' }}</span>
      <button class="editor-secondary" aria-haspopup="dialog" @click="showProperties = true"><Icon icon="sliders-horizontal" :size="15" />文章属性</button>
      <button class="editor-secondary" @click="triggerMarkdownImport">导入 Markdown</button>
      <button class="editor-secondary" :disabled="!editForm.content" @click="downloadMarkdown">下载 Markdown</button>
      <button class="editor-primary" :disabled="saving || articleLoading || articleLoadFailed" @click="saveArticle">{{ saving ? '保存中…' : '保存文章' }}</button>
    </div>
    <AdminState v-if="articleLoading" kind="loading" title="正在加载文章…" />
    <AdminState v-else-if="articleLoadFailed" kind="error" title="无法读取文章" description="请重试后再编辑，避免覆盖原有内容。"><button class="admin-retry" @click="fetchArticle(String(route.params.path))">重新加载</button></AdminState>
    <!-- 主要布局网格 -->
    <div v-else class="editor-workspace" :class="`editor-workspace--${editorMode}`">

      <!-- 左侧：编辑区域 -->
      <div v-show="editorMode !== 'preview'" class="editor-writing flex flex-col gap-6">

        <!-- 标题输入块 (突出显示) -->
        <div class="editor-title">
          <label class="block text-xs font-semibold text-gray-500 dark:text-gray-400 uppercase tracking-wider mb-2 ml-1">
            文章标题
          </label>
          <n-input
              v-model:value="editForm.title"
              placeholder="请输入文章标题..."
              class="text-2xl font-bold bg-transparent!"
              type="textarea"
              :autosize="{ minRows: 1, maxRows: 3 }"
              :bordered="false"
          >
            <template #suffix>
              <Icon icon="pencil" class="text-gray-400 text-xl" />
            </template>
          </n-input>
        </div>

        <!-- 正文编辑区域 -->
        <AdminSurface class="ios-card flex flex-col min-h-[500px] relative group">
          <div class="editor-body-label">Markdown 正文</div>
          <n-form ref="formRef" :model="editForm" :rules="rules" class="flex-1">
            <n-form-item path="content" :show-label="false" class="h-full mb-0!" content-class="h-full" feedback-class="hidden">
              <n-input
                  v-model:value="editForm.content"
                  type="textarea"
                  placeholder="# 开始你的创作..."
                  class="bg-transparent! font-mono text-[15px] leading-relaxed p-4 h-full!"
                  :bordered="false"
                  :autosize="{
                     minRows: 3,
                  }"
              />
            </n-form-item>
          </n-form>

          <!-- 底部字符统计模拟 -->
          <div class="editor-character-count">
            {{ editForm.content?.length || 0 }} 字符
          </div>
        </AdminSurface>
      </div>

      <!-- 右侧：实时预览 (Sticky) -->
      <div v-show="editorMode !== 'edit'" class="editor-preview flex flex-col gap-4">
        <div class="flex items-center justify-between px-2">
          <h3 class="text-lg font-semibold text-gray-800 dark:text-gray-200 flex items-center gap-2">
            <Icon icon="eye" class="text-indigo-500" />
            实时预览
          </h3>
          <span class="text-xs px-2 py-1 rounded-md bg-gray-200 dark:bg-gray-800 text-gray-500 font-mono">Preview</span>
        </div>

        <!-- 模拟 iPad/Paper 效果 -->
        <AdminSurface class="ios-card flex-1 overflow-hidden flex flex-col">
          <div class="flex-1 overflow-y-auto custom-scrollbar p-8 bg-white dark:bg-[#1c1c1e]">
            <div class="max-w-none prose dark:prose-invert prose-slate mx-auto">
              <MarkdownComponent :content="previewContent" :show-nav="false"/>
            </div>
          </div>
        </AdminSurface>
      </div>

      <AdminModal v-model:show="showProperties" title="文章属性" style="--admin-modal-width: 34rem">
        <!-- 元数据设置组 (类似 iOS 设置列表风格) -->
        <div class="ios-group">
          <!-- 路径设置 -->
          <div class="ios-list-item">
            <div class="ios-label">
              <Icon icon="link" class="text-blue-500 text-xl" />
              <span>路径 ID</span>
            </div>
            <div class="ios-input-wrapper">
              <n-input
                  v-model:value="editForm.path"
                  :disabled="!!editingArticle"
                  placeholder="Unique Path"
                  class="text-right bg-transparent! ios-input-reset"
                  :bordered="false"
              />
            </div>
          </div>

          <!-- 分类选择 -->
          <div class="ios-list-item">
            <div class="ios-label">
              <Icon icon="folder-open" class="text-orange-500 text-xl" />
              <span>所属分类</span>
            </div>
            <div class="ios-input-wrapper w-1/2">
              <n-select
                  v-model:value="editForm.categoryName"
                  :options="categoryOptions"
                  placeholder="选择分类"
                  filterable
                  clearable
                  tag
                  class="ios-select-reset"
                  :bordered="false"
                  @update:value="handleCategoryChange"
              />
            </div>
          </div>

          <!-- 权限选择 -->
          <div class="ios-list-item text-gray-400">
            <div class="ios-label">
              <Icon icon="shield-user" class="text-green-500 text-xl" />
              <span>访问权限</span>
            </div>
            <div class="ios-input-wrapper w-1/2">
              <n-select
                  v-model:value="editForm.identity"
                  :options="identityOptions"
                  placeholder="选择权限"
                  class="ios-select-reset"
                  :bordered="false"
              />
            </div>
          </div>

          <div class="ios-list-item text-gray-400">
            <div class="ios-label">
              <Icon icon="building-complex" class="text-cyan-500 text-xl" />
              <span>限定部门</span>
            </div>
            <div class="ios-input-wrapper w-1/2">
              <n-select
                  v-model:value="editForm.visibleToDepartment"
                  :options="departmentOptions"
                  placeholder="不限部门"
                  filterable
                  clearable
                  class="ios-select-reset"
                  :bordered="false"
              />
            </div>
          </div>

          <div class="px-6 py-2 bg-gray-50/50 dark:bg-white/5">
            <p class="text-xs text-gray-400 dark:text-gray-500">
              路径设定后无法更改；限定部门留空时按访问权限向所有符合职级的成员开放。
            </p>
          </div>
        </div>


      </AdminModal>

    </div>
  </div>
</template>

<script setup lang="ts">
import AdminState from '@/components/admin/AdminState.vue'
import AdminModal from '@/components/admin/AdminModal.vue'
import AdminSurface from '@/components/admin/AdminSurface.vue'
import { ref, computed, onMounted, onBeforeUnmount } from 'vue'
import { useRoute, useRouter, onBeforeRouteLeave } from 'vue-router'
import { useMessage, NForm, NFormItem, NInput, NSelect, NButton, NModal } from 'naive-ui'
import Icon from '@/components/Icon.vue'
import { ArticleService } from '../../services/ArticleService'
import type { ArticleModel, ArticleCreateDto, ArticleUpdateDto, CategoryModel } from '../../models'
import MarkdownComponent from '../../components/MarkdownComponent.vue'
import { useLayoutStore } from '../../stores/LayoutStore'
import { useAuthorizationStore } from '../../stores/Authorization'
import { CategoryService } from '../../services/CategoryService'
import { DepartmentService } from '../../services/DepartmentService'

// --- Types ---
interface EditFormType {
  path: string
  title: string
  content: string
  identity: 'Member' | 'Department' | 'Minister' | 'President' | 'Founder'
  visibleToDepartment: string | null
  categoryName?: string
  lastWriteTime: string
}

// --- State ---
const route = useRoute()
const router = useRouter()
const message = useMessage()
const layoutStore = useLayoutStore()

const saving = ref(false)
const showProperties = ref(false)
const articleLoading = ref(Boolean(route.params.path))
const articleLoadFailed = ref(false)
const saveFailed = ref(false)
const editorModes = [{label: '编辑', value: 'edit'}, {label: '预览', value: 'preview'}, {label: '双栏', value: 'split'}] as const
const editorMode = ref<'edit' | 'preview' | 'split'>('edit')
const savedForm = ref('')
const editingArticle = ref<ArticleModel | null>(null)
const formRef = ref<InstanceType<typeof NForm> | null>(null)
const fileInput = ref<HTMLInputElement | null>(null)
const categoryOptions = ref<Array<{ label: string, value: string }>>([])
const departmentOptions = ref<Array<{ label: string, value: string }>>([])
const showImportModeModal = ref(false)
const pendingFileName = ref('')
const pendingMarkdownContent = ref('')

const editForm = ref<EditFormType>({
  path: '',
  title: '',
  content: '',
  identity: 'Member',
  visibleToDepartment: null,
  categoryName: '',
  lastWriteTime: new Date().toISOString(),
})

savedForm.value = JSON.stringify(editForm.value)
const isDirty = computed(() => JSON.stringify(editForm.value) !== savedForm.value)
const protectUnload = (event: BeforeUnloadEvent) => {
  if (isDirty.value || saving.value) { event.preventDefault(); event.returnValue = ''; }
}
onBeforeRouteLeave(() => !saving.value && (!isDirty.value || window.confirm('文章尚未保存，确定放弃更改并离开吗？')))

const authorizationStore = useAuthorizationStore()

const allIdentityOptions = [
  { label: '所有人 (Member)', value: 'Member' },
  { label: '部员仅见 (Department)', value: 'Department' },
  { label: '部长仅见 (Minister)', value: 'Minister' },
  { label: '社长仅见 (President)', value: 'President' },
  { label: '创始人 (Founder)', value: 'Founder' }
]

// 与后端 ArticleAccessPolicy 一致：数值越小职级越高。
// 只能把文章权限设置为自己职级或更宽松的档位，否则后端会拒绝。
const identityLevels: Record<string, number> = {
  Founder: 0,
  President: 1,
  Minister: 2,
  Department: 3,
  Member: 4
}

const identityOptions = computed(() => {
  const currentLevel = identityLevels[authorizationStore.getRole ?? 'Member'] ?? 4
  return allIdentityOptions.filter(option => identityLevels[option.value] >= currentLevel)
})

// --- Computed ---
const previewContent = computed(() => {
  return {
    title: editForm.value.title || '无标题文章',
    date: editForm.value.lastWriteTime,
    watch: 0,
    content: editForm.value.content || '> 输入正文以查看预览…'
  }
})

const rules = {
  path: { required: true, message: '请输入文章路径', trigger: 'blur' },
  title: { required: true, message: '请输入文章标题', trigger: 'blur' },
  content: { required: true, message: '请输入文章内容', trigger: 'blur' }
}

// --- Methods ---
const fetchCategoryOptions = async () => {
  try {
    const categories = await CategoryService.getAllCategories()
    categoryOptions.value = categories.map((category: CategoryModel) => ({
      label: category.name,
      value: category.name
    }))
  } catch (error) {
    console.error('Primary category fetch failed, using fallback:', error)
    try {
      const categoryArticles = await ArticleService.getAllCategoryArticles()
      categoryOptions.value = Object.keys(categoryArticles).map(cat => ({
        label: cat,
        value: cat
      }))
    } catch (fallbackError) {
      console.error('Fallback category fetch failed:', fallbackError)
    }
  }
}

const fetchDepartmentOptions = async () => {
  try {
    const departments = await DepartmentService.getAllDepartments()
    departmentOptions.value = departments.map(department => ({
      label: department.name,
      value: department.name
    }))
  } catch (error) {
    console.error('Department fetch failed:', error)
    message.error('无法加载部门列表')
  }
}

const handleCategoryChange = (categoryName: string) => {
  editForm.value.categoryName = categoryName
}

const goBack = () => {
  router.push('/Centre/Article')
}

const triggerMarkdownImport = () => {
  fileInput.value?.click()
}

const handleMarkdownFileChange = async (event: Event) => {
  const input = event.target as HTMLInputElement
  const file = input.files?.[0]
  input.value = ''
  if (!file) return

  if (!file.name.toLowerCase().endsWith('.md')) {
    message.error('请选择 Markdown 文件（.md）')
    return
  }

  try {
    pendingMarkdownContent.value = (await file.text()).replace(/^\uFEFF/, '')
    pendingFileName.value = file.name
    showImportModeModal.value = true
  } catch (error) {
    message.error('读取 Markdown 文件失败: ' + (error instanceof Error ? error.message : String(error)))
  }
}

const cancelMarkdownImport = () => {
  showImportModeModal.value = false
  pendingMarkdownContent.value = ''
  pendingFileName.value = ''
}

const applyMarkdownImport = (mode: 'overwrite' | 'append') => {
  const importedContent = pendingMarkdownContent.value
  if (mode === 'overwrite') {
    editForm.value.content = importedContent
  } else {
    const currentContent = editForm.value.content.replace(/\r\n?/g, '\n')
    const normalizedImportedContent = importedContent.replace(/\r\n?/g, '\n')
    editForm.value.content = currentContent && normalizedImportedContent
      ? `${currentContent.replace(/\n+$/, '')}\n\n${normalizedImportedContent.replace(/^\n+/, '')}`
      : currentContent + normalizedImportedContent
  }

  message.success(mode === 'overwrite' ? 'Markdown 内容已覆盖' : 'Markdown 内容已续写')
  cancelMarkdownImport()
}

const sanitizeFileName = (value: string) => {
  const sanitized = value.trim().replace(/[\\/:*?"<>|]/g, '-').replace(/\s+/g, '-').replace(/-+/g, '-')
  return sanitized || 'article'
}

const downloadMarkdown = () => {
  const name = sanitizeFileName(editForm.value.title || editForm.value.path)
  const blob = new Blob([editForm.value.content || ''], { type: 'text/markdown;charset=utf-8' })
  const downloadUrl = URL.createObjectURL(blob)
  const link = document.createElement('a')
  link.href = downloadUrl
  link.download = `${name}.md`
  document.body.appendChild(link)
  link.click()
  setTimeout(() => {
    document.body.removeChild(link)
    URL.revokeObjectURL(downloadUrl)
  }, 100)
  message.success('Markdown 文件已下载')
}

const fetchArticle = async (path: string) => {
  articleLoading.value = true
  articleLoadFailed.value = false
  try {
    const article = await ArticleService.getArticleByPath(path)
    editingArticle.value = article
    editForm.value = {
      path: article.path,
      title: article.title || '',
      content: article.content || '',
      identity: (article.identity as EditFormType['identity']) || 'Member',
      visibleToDepartment: article.visibleToDepartment || null,
      categoryName: article.categoryName || '',
      lastWriteTime: article.lastWriteTime || new Date().toISOString(),
    }
    savedForm.value = JSON.stringify(editForm.value)
  } catch (error) {
    articleLoadFailed.value = true
    message.error('获取文章失败: ' + (error instanceof Error ? error.message : String(error)))
  } finally {
    articleLoading.value = false
  }
}

const saveArticle = async () => {
  if (!formRef.value || saving.value || articleLoading.value || articleLoadFailed.value) return
  if (!editForm.value.title.trim() || !editForm.value.path.trim()) { message.warning('请填写文章标题和路径 ID'); editorMode.value = 'edit'; if (!editForm.value.path.trim()) showProperties.value = true; return }
  try {
    await formRef.value.validate()
  } catch (error) {
    message.error('请完善必填信息')
    return
  }

  try {
    saving.value = true
    saveFailed.value = false
    const snapshot = JSON.stringify(editForm.value)
    const dto = {
      title: editForm.value.title,
      content: editForm.value.content,
      identity: editForm.value.identity,
      visibleToDepartment: editForm.value.visibleToDepartment ?? undefined,
      category: editForm.value.categoryName,
    }

    if (editingArticle.value) {
      await ArticleService.updateArticle(editForm.value.path, dto satisfies ArticleUpdateDto)
      message.success('已更新')
    } else {
      editingArticle.value = await ArticleService.createArticle({ ...dto, path: editForm.value.path } satisfies ArticleCreateDto)
      message.success('已发布')
    }
    savedForm.value = snapshot
  } catch (error) {
    saveFailed.value = true
    message.error('保存失败: ' + (error instanceof Error ? error.message : String(error)))
  } finally {
    saving.value = false
  }
}

// --- Lifecycle ---
onMounted(async () => {
  window.addEventListener('beforeunload', protectUnload)
  layoutStore.setShowPageActions(false)

  await Promise.all([fetchCategoryOptions(), fetchDepartmentOptions()])
  const articlePath = route.params.path as string
  if (articlePath) {
    await fetchArticle(articlePath)
  }
  // Header Setup
  layoutStore.setPageHeader(
      editingArticle.value ? '编辑文章' : '新建文章',
      ''
  )
})

onBeforeUnmount(() => {
  window.removeEventListener('beforeunload', protectUnload)
  layoutStore.clearPageHeader()
})
</script>

<style scoped>
/* iOS/Apple Design Language Utilities */

/* 卡片基座 */
.ios-card {
  background-color: #ffffff;
  border-radius: 1rem;
  border: 1px solid rgba(229, 231, 235, 0.6);
  overflow: hidden;
  transition: all 0.3s ease;
  box-shadow: 0 2px 8px rgba(0, 0, 0, 0.04);
}

.dark .ios-card {

  border: 1px solid rgba(31, 41, 55, 0.6);

}

/* 编辑器高度自适应 */
:deep(.n-form-item-blank) {
  height: 100%;
}

:deep(.n-form-item .n-form-item-blank) {
  height: 100%;
}

:deep(.n-form-item .n-form-item-blank .n-input) {
  height: 100%;
}

:deep(.n-form-item .n-form-item-blank .n-input .n-input__textarea-el) {
  height: 100% !important;
}

/* 分组容器 (类似 iOS Settings) */
.ios-group {
  background-color: var(--admin-surface);
  border-radius: 1rem;
  border: 1px solid rgba(229, 231, 235, 0.6);
  overflow: hidden;
}

.dark .ios-group {
  background-color: var(--admin-surface);
  border: 1px solid rgba(31, 41, 55, 0.6);
}

/* 列表项 */
.ios-list-item {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 1rem;
  border-bottom: 1px solid rgb(243, 244, 246);
  height: 3.5rem;
  transition: colors 0.2s ease;
}

.ios-list-item:last-child {
  border-bottom: none;
}

.ios-list-item:hover {
  background-color: rgba(249, 250, 251, 1);
}

.dark .ios-list-item {
  border-bottom: 1px solid rgb(31, 41, 55);
}

.dark .ios-list-item:hover {
  background-color: rgba(255, 255, 255, 0.05);
}

/* 列表左侧标签 */
.ios-label {
  display: flex;
  align-items: center;
  gap: 0.75rem;
  font-size: 0.875rem;
  font-weight: 500;
  color: rgb(55, 65, 81);
}

.dark .ios-label {
  color: rgb(229, 231, 235);
}

/* 输入框 Wrapper (去边框) */
.ios-input-wrapper {
  flex: 1;
  display: flex;
  justify-content: flex-end;
}

/* Override NaiveUI Default Styles for cleaner look */
:deep(.ios-input-reset .n-input__input-el),
:deep(.ios-input-reset .n-input__textarea-el) {
  text-align: right;
  font-family: -apple-system, BlinkMacSystemFont, "SF Pro Text", "Helvetica Neue", sans-serif;
}

/* 自定义 Select 文字靠右 */
:deep(.ios-select-reset .n-base-selection-label) {
  text-align: right;
  justify-content: flex-end;
  background-color: transparent !important;
}

:deep(.ios-select-reset .n-base-selection) {
  --n-border: none !important;
  --n-box-shadow-active: none !important;
  --n-box-shadow-focus: none !important;
  background-color: transparent !important;
}

/* 滚动条美化 */
.custom-scrollbar::-webkit-scrollbar {
  width: 6px;
}

.custom-scrollbar::-webkit-scrollbar-track {
  background: transparent;
}

.custom-scrollbar::-webkit-scrollbar-thumb {
  background-color: rgba(156, 163, 175, 0.3);
  border-radius: 20px;
}

.dark .custom-scrollbar::-webkit-scrollbar-thumb {
  background-color: rgba(255, 255, 255, 0.2);
}

/* Dark Mode Text Adjustments */
.dark .ios-list-item {
  border-color: rgb(31, 41, 55);
}


.editor-taskbar { display: flex; flex-wrap: wrap; align-items: center; gap: .625rem; margin-bottom: 1.5rem; }
.editor-secondary, .editor-primary { padding: .625rem .875rem; border-radius: .625rem; font-size: .8125rem; }
.editor-secondary { background: var(--admin-raised); color: var(--admin-text); }
.editor-primary { background: #0066cc; color: white; font-weight: 600; }
.editor-taskbar button:disabled { opacity: .5; cursor: not-allowed; }
.editor-save-status { flex: 1; color: var(--admin-secondary); font-size: .75rem; min-width: 8rem; }
.editor-modes { display: flex; padding: .1875rem; background: var(--admin-raised); border-radius: .625rem; }
.editor-modes button { padding: .375rem .75rem; border-radius: .4375rem; font-size: .8125rem; }
.editor-modes button[aria-pressed=true] { background: var(--admin-surface); box-shadow: 0 1px 3px #00000015; }
.editor-workspace { display: grid; grid-template-columns: minmax(0, 1fr); gap: 1.5rem; max-width: 100rem; margin-inline: auto; }
.editor-writing, .editor-preview { min-width: 0; }
.editor-properties summary { font-size: .8125rem; font-weight: 600; color: var(--admin-secondary); padding: 0 .5rem .75rem; cursor: pointer; }
.editor-body-label { padding: .75rem 1rem; border-bottom: 1px solid var(--admin-border); font-size: .75rem; color: var(--admin-secondary); }
.editor-character-count { padding: .625rem 1rem; text-align: right; color: var(--admin-secondary); font-size: .75rem; }
.editor-preview { min-height: 32rem; }
.editor-title { padding: .5rem 0; }
.editor-title :deep(.n-input__textarea-el) { font-size: 1.75rem; font-weight: 600; line-height: 1.25; }
.article-editor-page { container-type: inline-size; }
.editor-workspace--edit, .editor-workspace--preview { max-width: 56rem; }
.editor-secondary { display: inline-flex; align-items: center; gap: .375rem; }
@container (min-width: 60rem) {
  .editor-workspace--split { grid-template-columns: minmax(0, 1fr) minmax(0, 1fr); }
  .editor-workspace--split .editor-preview { position: sticky; top: 1rem; max-height: calc(100dvh - 8rem); overflow: auto; }
}
@container (max-width: 59.99rem) { .editor-workspace--split { gap: 1.5rem; } }
</style>
