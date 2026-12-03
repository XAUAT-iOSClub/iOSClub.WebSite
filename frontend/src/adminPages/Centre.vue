<script setup lang="ts">
import ToolLaunchGrid from '@/components/centre/ToolLaunchGrid.vue'
import AdminState from '@/components/admin/AdminState.vue'
import AdminPageHeading from '@/components/admin/AdminPageHeading.vue'
import AdminSurface from '@/components/admin/AdminSurface.vue'
import {ref, onMounted, computed} from 'vue'
import {useRouter} from 'vue-router'
import {useMessage} from 'naive-ui'
import Icon from '@/components/Icon.vue'
import {ToolService} from '../services/ToolService'
import {UserService} from '../services/UserService'
import {DataCentreService} from "../services/DataCentreService"
import {AuthService} from "../services/AuthService"
import {ApiError} from '../services/ApiService'
import {ErrorCode} from '../constants/ErrorCode'


const router = useRouter()
const message = useMessage()

// --- Interfaces ---
interface UserInfo {
  name: string
  id: string
  role: string
  isAdmin: boolean
  gender: string
}

interface Tool {
  id?: number
  name: string
  icon?: string
  url: string
  description?: string
}

interface Statistics {
  members: number
  staffs: number
  resources: number
  departments: number
}

// --- State ---
const userInfo = ref<UserInfo>({
  name: '',
  id: '',
  role: '',
  isAdmin: false,
  gender: '男'
})

const tools = ref<Tool[]>([])
// null 表示没有可用的统计数据；失败时保持 null，避免把示例值或 0 当成结果。
const statistics = ref<Statistics | null>(null)
const statisticsUnavailable = ref(false)
const toolsUnavailable = ref(false)

const loading = ref({
  tools: true,
  resources: true,
  departments: true,
  statistics: true
})

// --- Computed ---
const welcomeMessage = computed(() => {
  const hour = new Date().getHours()
  if (hour < 6) return '凌晨好'
  if (hour < 12) return '早上好'
  if (hour < 18) return '下午好'
  return '晚上好'
})

// --- Methods ---

const getRoleText = (role: string): string => {
  const map: Record<string, string> = {
    'Founder': '创始人',
    'President': '社长/团支书',
    'Minister': '部长/副部长',
    'Department': '部员',
    'Member': '成员',
  }
  return map[role] || role
}

// --- Actions ---
const goToPersonalData = () => router.push('/Centre/PersonalData')
const goToResources = () => router.push('/Centre/Resources')
const goToDepartment = () => router.push('/Centre/Department')


// --- Data Fetching ---
// 这里保留原有逻辑，仅做 TS 类型适配和轻微简化
const fetchTools = async () => {
  try {
    loading.value.tools = true
    toolsUnavailable.value = false
    const res = await ToolService.getTools()
    tools.value = res.links || []
  } catch (error) {
    toolsUnavailable.value = true
  } finally {
    loading.value.tools = false
  }
}

const fetchUserInfo = async () => {
  try {
    const userData = await UserService.getUserData()
    userInfo.value = {
      name: userData.userName,
      id: userData.userId,
      role: userData.identity || 'Member',
      isAdmin: ['Founder', 'President', 'Minister'].includes(userData.identity),
      gender: userData.gender || '男'
    }
  } catch (error: any) {
    // 账号模型约定每个账号都必须有 Student 档案。UserNotFound 表示账号没有学生档案，
    // 属于不受支持的账号，不能再用 JWT 里的姓名/角色兜底继续使用站点。
    const authErrorCodes: number[] = [ErrorCode.Unauthorized, ErrorCode.LoginExpired, ErrorCode.InvalidToken]
    const isAuthFailure = error instanceof ApiError
      && (error.code === 401 || authErrorCodes.includes(error.errorCode))
    const isUnsupportedAccount = error instanceof ApiError
      && error.errorCode === ErrorCode.UserNotFound

    if (isAuthFailure || isUnsupportedAccount) {
      AuthService.clearTokens()
      if (isUnsupportedAccount) message.error('账号没有学生档案，请联系管理员')
      router.push('/login')
      return
    }

    console.error('获取用户信息失败:', error)
    message.error(error?.message || '用户信息加载失败')

    // 其他临时错误（5xx、网络）仍用 JWT 信息兜底，避免一次接口波动就把用户踢出登录。
    const claims: any = AuthService.getCurrentUserInfo() || {}
    const role = claims['http://schemas.microsoft.com/ws/2008/06/identity/claims/role'] || 'Member'
    userInfo.value = {
      name: claims['unique_name'] || '用户',
      id: claims['sub'] || '',
      role,
      isAdmin: ['Founder', 'President', 'Minister'].includes(role),
      gender: '男'
    }
  }
}

const fetchStatistics = async () => {
  if (!userInfo.value.isAdmin) {
    return
  }
  loading.value.statistics = true
  statisticsUnavailable.value = false
  try {
    statistics.value = await DataCentreService.getCentreData()
  } catch (e) {
    console.error('获取统计数据失败:', e)
    statistics.value = null
    statisticsUnavailable.value = true
  } finally {
    loading.value.statistics = false
  }
}

onMounted(async () => {
  // 先获取用户信息（后续 fetchStatistics 依赖 isAdmin 判断）
  await fetchUserInfo()
  // 工具和统计数据并行加载
  await Promise.allSettled([
    fetchTools(),
    fetchStatistics(),
  ])
})

</script>


<template>
  <div class="admin-page centre-home">
    <AdminPageHeading title="控制中心" :description="`${welcomeMessage}，${userInfo.name || '欢迎回来'}`" />
    <AdminSurface class="centre-profile">
      <span class="centre-avatar" aria-hidden="true">{{ userInfo.name.slice(0, 1) || 'i' }}</span>
      <div class="centre-profile-info"><h2>{{ userInfo.name || '正在读取资料…' }}</h2><p>{{ getRoleText(userInfo.role) }}<span v-if="userInfo.id"> · {{ userInfo.id }}</span></p></div>
      <button class="centre-link" @click="goToPersonalData">个人资料 <Icon icon="chevron-right" :size="16" /></button>
    </AdminSurface>
    <section v-if="userInfo.isAdmin" class="centre-section">
      <h3>社团管理</h3>
      <AdminSurface class="centre-directory">
        <button class="centre-entry" @click="router.push('/Centre/MemberData')"><span class="entry-icon"><Icon icon="users-round" :size="21" /></span><span><strong>成员名册</strong><small>{{ loading.statistics ? '正在读取成员数量…' : statistics ? `共 ${statistics.members} 位成员` : '成员数量暂不可用' }}</small></span><Icon icon="chevron-right" :size="17" /></button>
        <button class="centre-entry" @click="goToResources"><span class="entry-icon"><Icon icon="folder" :size="21" /></span><span><strong>社团资源</strong><small>{{ statistics ? `共 ${statistics.resources} 个资源` : '浏览与维护社团资源' }}</small></span><Icon icon="chevron-right" :size="17" /></button>
        <button class="centre-entry" @click="goToDepartment"><span class="entry-icon"><Icon icon="building-2" :size="21" /></span><span><strong>部门与组织</strong><small>{{ statistics ? `${statistics.departments} 个部门 · 管理团队与成员` : '查看部门职责与成员' }}</small></span><Icon icon="chevron-right" :size="17" /></button>
      </AdminSurface>
      <div v-if="statisticsUnavailable" class="centre-inline-error" role="status"><span>统计数据暂不可用</span><button class="centre-link" :disabled="loading.statistics" @click="fetchStatistics">{{ loading.statistics ? '重试中…' : '重试' }}</button></div>
    </section>
    <section class="centre-section"><h3>iTools <span>常用社团工具</span></h3>
      <AdminSurface>
        <AdminState v-if="loading.tools" kind="loading" title="正在加载工具…" />
        <AdminState v-else-if="toolsUnavailable" kind="error" title="工具暂不可用"><button class="admin-retry" @click="fetchTools">重新加载</button></AdminState>
        <AdminState v-else-if="!tools.length" title="暂无可用工具" description="工具发布后将在这里显示。" />
        <ToolLaunchGrid v-else :tools="tools" />
      </AdminSurface>
    </section>
  </div>
</template>
<style scoped>
.centre-home { max-width: 76rem !important; }
.centre-profile { display: flex; gap: 1rem; align-items: center; flex-wrap: wrap; padding: 1.25rem; }
.centre-avatar { display: grid; place-items: center; width: 3rem; height: 3rem; background: var(--admin-selection); color: var(--admin-accent); border-radius: 50%; font-size: 1.25rem; font-weight: 600; }
.centre-profile-info { flex: 1; min-width: 8rem; }
.centre-profile-info h2 { font-size: 1.0625rem; font-weight: 600; }
.centre-profile-info p { font-size: .8125rem; color: var(--admin-secondary); margin-top: .25rem; overflow-wrap: anywhere; }
.centre-link { display: inline-flex; gap: .5rem; align-items: center; color: var(--admin-accent); padding: .5rem; font-size: .8125rem; }
.centre-section { margin-top: 1.75rem; }
.centre-section h3 { font-size: 1.0625rem; font-weight: 600; margin: 0 0 .75rem .25rem; }
.centre-section h3 span { font-size: .8125rem; font-weight: 400; color: var(--admin-secondary); margin-left: .75rem; }
.centre-directory { overflow: hidden; }
.centre-entry { display: flex; width: 100%; align-items: center; gap: .875rem; padding: 1rem 1.25rem; text-align: left; border-bottom: 1px solid var(--admin-border); }
.centre-entry:last-child { border: 0; }
.centre-entry:hover { background: var(--admin-raised); }
.centre-entry > span:nth-child(2) { flex: 1; min-width: 0; }
.centre-entry strong, .centre-entry small { display: block; }
.centre-entry strong { font-size: .9375rem; font-weight: 500; }
.centre-entry small { margin-top: .25rem; font-size: .75rem; color: var(--admin-secondary); }
.entry-icon { width: 2.5rem; height: 2.5rem; display: grid; place-items: center; background: var(--admin-selection); color: var(--admin-accent); border-radius: .625rem; }
.centre-entry > svg { color: var(--admin-secondary); }
.centre-inline-error { display: flex; align-items: center; justify-content: space-between; padding: .5rem; font-size: .8125rem; color: var(--admin-secondary); }
</style>
