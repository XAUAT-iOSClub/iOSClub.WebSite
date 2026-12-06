<script setup lang="ts">
import ArticleDocumentList from './components/ArticleDocumentList.vue'
import AdminState from '@/components/admin/AdminState.vue'
import AdminSurface from '@/components/admin/AdminSurface.vue'
import { ref, computed, onMounted, onBeforeUnmount } from 'vue'
import { useRouter } from 'vue-router'
import { useDialog, useMessage } from 'naive-ui'
// 图标统一使用 Lucide
import Icon from '@/components/Icon.vue'
import { ArticleService } from '../../services/ArticleService'
import type { ArticleModel } from '../../models'
import { useLayoutStore } from '../../stores/LayoutStore'
import { useAuthorizationStore } from '../../stores/Authorization'

const router = useRouter()
const dialog = useDialog()
const message = useMessage()
const layoutStore = useLayoutStore()
const authorizationStore = useAuthorizationStore()

const articles = ref<ArticleModel[]>([])
const loading = ref(true)
const loadFailed = ref(false)
const keyword = ref('')
const categoryFilter = ref('')
const categoryNames = computed(() => [...new Set(articles.value.map(article => article.categoryName).filter(Boolean))].sort())
const filteredArticles = computed(() => articles.value.filter(article =>
  (!categoryFilter.value || article.categoryName === categoryFilter.value) &&
  (!keyword.value.trim() || `${article.title} ${article.path}`.toLocaleLowerCase().includes(keyword.value.trim().toLocaleLowerCase()))
))

// 分类写操作只允许 Founder / President（后端 CategoryController 同样的边界）。
const canManageCategories = computed(() =>
  ['Founder', 'President'].includes(authorizationStore.getRole || '')
)

// --- 业务逻辑 ---

const getIdentityLabel = (identity: string) => {
  const options: Record<string, string> = {
    'Member': '所有人',
    'Department': '部员',
    'Minister': '部长',
    'President': '社长',
    'Founder': '创始人'
  }
  return options[identity] || '未知'
}

const getAccessLabel = (article: ArticleModel) =>
  article.visibleToDepartment || getIdentityLabel(article.identity || '')

const formatDate = (dateString: string) => {
  if (!dateString) return '未设置日期'
  try {
    const date = new Date(dateString)
    // 使用更符合中文阅读习惯的短日期格式
    return new Intl.DateTimeFormat('zh-CN', {
      year: 'numeric',
      month: '2-digit',
      day: '2-digit'
    }).format(date)
  } catch {
    return dateString
  }
}

const fetchArticles = async () => {
  try {
    loading.value = true
    loadFailed.value = false
    const data = await ArticleService.getAllArticles()
    articles.value = Array.isArray(data) ? data : []
  } catch (error) {
    loadFailed.value = true
    message.error('无法加载文章: ' + String(error))
  } finally {
    loading.value = false
  }
}

const openCreateModal = () => {
  router.push('/Centre/Article/edit')
}

const editArticle = (article: ArticleModel) => {
  router.push(`/Centre/Article/edit/${article.path}`)
}

const goToCategoryManager = () => {
  router.push('/Centre/Category')
}

const deleteArticle = (article: ArticleModel) => {
  // 使用原生样式的确认 (或 NaiveUI 定制)
  dialog.warning({
    title: '删除文章',
    content: `此操作将永久删除“${article.title}”，且不可恢复。`,
    positiveText: '删除',
    negativeText: '取消',
    // 应用一点样式调整
    maskClosable: false,
    onPositiveClick: async () => {
      try {
        await ArticleService.deleteArticle(article.path)
        message.success('已永久删除') // 删除不可恢复，与确认弹窗文案保持一致
        await fetchArticles()
      } catch (error) {
        message.error('删除失败')
      }
    }
  })
}

// --- 生命周期与 Layout ---

onMounted(() => {
  layoutStore.setPageHeader('文章库', '管理所有的社团发布内容')
  layoutStore.setShowPageActions(false)
  fetchArticles()
})

onBeforeUnmount(() => {
  layoutStore.clearPageHeader()
})
</script>


<template>
  <div class="admin-page article-library">
    <div class="library-toolbar">
      <div class="library-search"><Icon icon="search" :size="17" /><input v-model="keyword" aria-label="搜索文章标题或路径" placeholder="搜索文章标题或路径" /></div>
      <select v-model="categoryFilter" aria-label="按分类筛选"><option value="">全部分类</option><option v-for="name in categoryNames" :key="name" :value="name">{{ name }}</option></select>
      <button v-if="keyword || categoryFilter" class="library-secondary" @click="keyword = ''; categoryFilter = ''">清除筛选</button>
      <div class="library-actions"><button v-if="canManageCategories" class="library-secondary" @click="goToCategoryManager">分类管理</button><button class="library-primary" @click="openCreateModal">＋ 新建文章</button></div>
    </div>
    <p class="library-count" aria-live="polite">{{ loading ? '正在读取文章…' : loadFailed ? '文章暂不可用' : `共 ${articles.length} 篇文章${keyword || categoryFilter ? ` · 筛选到 ${filteredArticles.length} 篇` : ''}` }}</p>
    <AdminSurface class="library-surface">
      <AdminState v-if="loading" kind="loading" title="正在加载文章…" />
      <AdminState v-else-if="loadFailed" kind="error" title="无法读取文章" description="请重新加载文章列表。"><button class="admin-retry" @click="fetchArticles">重新加载</button></AdminState>
      <AdminState v-else-if="!articles.length" title="创建第一篇文章" description="在这里编写和管理社团内容。"><button class="admin-retry" @click="openCreateModal">新建文章</button></AdminState>
      <AdminState v-else-if="!filteredArticles.length" title="没有匹配的文章" description="试试其他关键词或清除筛选。"><button class="admin-retry" @click="keyword = ''; categoryFilter = ''">清除筛选</button></AdminState>
      <ArticleDocumentList v-else :articles="filteredArticles" :access-label="getAccessLabel" :format-date="formatDate" @edit="editArticle" @remove="deleteArticle" />
    </AdminSurface>
  </div>
</template>

<style scoped>
.library-toolbar { display: flex; gap: .75rem; align-items: center; flex-wrap: wrap; }
.library-search { display: flex; gap: .5rem; align-items: center; padding: .625rem .875rem; border: 1px solid var(--admin-border); background: var(--admin-surface); border-radius: .625rem; flex: 1; min-width: 12rem; max-width: 26rem; color: var(--admin-secondary); }
.library-search input { background: transparent; outline: 0; color: var(--admin-text); width: 100%; min-width: 0; }
.library-search:focus-within { outline: 2px solid var(--admin-accent); outline-offset: 2px; }
select { padding: .625rem .75rem; background: var(--admin-surface); border: 1px solid var(--admin-border); border-radius: .625rem; max-width: 100%; }
.library-actions { margin-left: auto; display: flex; gap: .5rem; }
.library-primary, .library-secondary { padding: .625rem 1rem; border-radius: .625rem; font-weight: 600; }
.library-primary { background: var(--admin-primary-fill); color: white; }
.library-secondary { background: var(--admin-raised); color: var(--admin-text); }
.library-count { margin: 1rem .25rem; font-size: .8125rem; color: var(--admin-secondary); }
.library-surface { overflow: hidden; }
@media (max-width: 600px) { .library-search { max-width: none; flex-basis: 100%; } .library-actions { margin-left: 0; flex-wrap: wrap; } }
</style>
