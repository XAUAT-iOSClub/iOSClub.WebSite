<script setup lang="ts">
import AdminState from '@/components/admin/AdminState.vue'
import AdminToolbar from '@/components/admin/AdminToolbar.vue'
import { useAdminCharts } from '@/composables/useAdminCharts'
const { trackChart } = useAdminCharts()
import AdminSurface from '@/components/admin/AdminSurface.vue'
import AdminModal from '@/components/admin/AdminModal.vue'
import {ref, computed, h, onMounted, onBeforeUnmount, nextTick, defineComponent} from 'vue'
import { useDialog, useMessage } from 'naive-ui'
import { NDrawer, NDrawerContent, NSelect, NInput, NDataTable, NForm, NFormItem, NRadioGroup, NSpace, NRadio,  NTag } from 'naive-ui'
import Icon from '@/components/Icon.vue'
import {MemberQueryService} from '../services/MemberQueryService'
import {MemberManagementService} from '../services/MemberManagementService'
import {AdminBackupService} from '../services/AdminBackupService'
import {InfoService} from '../services/InfoService'
import {
  DataCentreService
} from '../services/DataCentreService'
import type {BackupStatus, MemberVO, StudentCreateDTO, StudentUpdateDTO, PaginatedMemberResponse} from '../models'
import type {
  AcademyCount,
  GenderCount,
  GradeCount,
  PoliticalCount,
  YearCount
} from '../services/DataCentreService'
import * as echarts from 'echarts'
import {useLayoutStore} from '../stores/LayoutStore';
import {useAuthorizationStore} from '../stores/Authorization';
import {filterInSchool} from '../lib/memberFilter';
import {TableColumn} from "naive-ui/es/data-table/src/interface";

// --- Types & Interfaces ---

const dialog = useDialog()
const message = useMessage()
const layoutStore = useLayoutStore()
const authorizationStore = useAuthorizationStore()

// 部长及以上可以看到备份状态，只有创始人和社长可以下载（服务端仍会再次校验）
const canViewBackupStatus = computed(() =>
  ['Founder', 'President', 'Minister'].includes(authorizationStore.getRole || '')
)
const canDownloadBackup = computed(() =>
  ['Founder', 'President'].includes(authorizationStore.getRole || '')
)
const backupDownloading = ref(false)
const backupStatus = ref<BackupStatus | null>(null)
const backupStatusError = ref('')
const backupNotice = computed(() => {
  if (backupStatusError.value) return {warning: true, text: backupStatusError.value}
  const status = backupStatus.value
  if (!status) return null
  const time = status.createdAt
    ? new Date(status.createdAt).toLocaleString('zh-CN', {dateStyle: 'medium', timeStyle: 'short'})
    : '未知'
  if (status.isStale) return {warning: true, text: `数据备份可能已中断，上次备份：${time}`}
  if (!status.financeFilesOk) return {warning: true, text: `财务文件备份失败，数据库上次备份：${time}`}
  return {warning: false, text: `上次备份：${time}`}
})

const loadBackupStatus = async () => {
  if (!canViewBackupStatus.value) return
  try {
    backupStatus.value = await AdminBackupService.getStatus()
  } catch (e: any) {
    backupStatusError.value = e?.message || '读取备份状态失败'
  }
}

// --- State ---
const showModal = ref(false)
const showPasswordModal = ref(false)
const searchTerm = ref('')
const searchItem = ref('username') // Default value matching options
const formRef = ref<any>(null)
const passwordFormRef = ref<any>(null)
const loading = ref(false)
const memberLoadFailed = ref(false)
const activeTab = ref('memberData')

// 新增 / 编辑模式：以前用 identity 是否为空判断，但列表数据的 identity 恒为非空
// （无 Staff 档案时后端回落为 Member），导致"新增"永远走 update 分支。
// 现在显式记录正在编辑的学号：null 表示新增。
const editingUserId = ref<string | null>(null)
// 新增成员时的初始密码由管理员设置（后端要求 >=8 位且含大写字母和数字）
const createPassword = ref('')
const createPasswordConfirm = ref('')
const createPasswordPattern = /^(?=.*[A-Z])(?=.*\d).{8,256}$/

const fileInput = ref<HTMLInputElement>()

// Pagination
const currentPage = ref(1)
const pageSize = ref(10)
const totalCount = ref(0)

// Dropdown
const dropdownOpen = ref(false)

// Chart Refs
const yearChartRef = ref<HTMLDivElement | null>(null)
const collegeChartRef = ref<HTMLDivElement | null>(null)
const gradeChartRef = ref<HTMLDivElement | null>(null)
const genderChartRef = ref<HTMLDivElement | null>(null)
const politicalChartRef = ref<HTMLDivElement | null>(null)

// Chart Instances
let yearChart: echarts.ECharts | null = null
let collegeChart: echarts.ECharts | null = null
let gradeChart: echarts.ECharts | null = null
let genderChart: echarts.ECharts | null = null
let politicalChart: echarts.ECharts | null = null

// --- Options ---
const searchItems = [
  {label: '姓名', value: 'username'},
  {label: '学号', value: 'userid'},
  {label: '学院', value: 'academy'},
  {label: '专业班级', value: 'classname'},
  {label: '手机号', value: 'phone_num'}
]

const tabs = [
  {label: '成员列表', value: 'memberData', icon: 'list'},
  {label: '历年趋势', value: 'yearData', icon: 'trending-up'},
  {label: '学院分布', value: 'collegeData', icon: 'school'},
  {label: '年级构成', value: 'gradeData', icon: 'chart-column'},
  {label: '性别比例', value: 'genderData', icon: 'venus-and-mars'},
  {label: '政治面貌', value: 'politicalData', icon: 'flag'},
]

// 学院列表由后端 /Info/academies 提供，避免与 SignRecord.Academies 校验漂移
const academyOptions = ref<{ label: string; value: string }[]>([])

const fetchAcademyOptions = async () => {
  try {
    const academies = await InfoService.getAcademies()
    academyOptions.value = academies.map(academy => ({label: academy, value: academy}))
  } catch (error: any) {
    message.error(error.message || '获取学院列表失败')
  }
}

const politicalLandscapeOptions = ['群众', '共青团员', '中共党员', '中共预备党员'].map(p => ({label: p, value: p}))
const genderOptions = ['男', '女']

// --- Data Models ---
const members = ref<MemberVO[]>([])
const currentMember = ref<MemberVO>({
  identity: '',
  userName: '',
  userId: '',
  academy: '',
  className: '',
  phoneNum: '',
  politicalLandscape: '',
  gender: '',
  joinTime: '',
  eMail: null
} as MemberVO)

const passwordForm = ref({
  newPassword: '',
  confirmPassword: ''
})

// --- Validation Rules ---
// 与后端 StudentUpdateDTO 的 DataAnnotations 保持一致
const namePattern = /^[\p{L}· ]{2,20}$/u
const studentIdPattern = /^\d{10}$/
const classNamePattern = /^.{2,20}$/
const emailPattern = /^[^\s@]+@[^\s@]+\.[^\s@]+$/

// 邮箱非必填：空值放行，只在填了内容时校验格式
const emailValidator = (_rule: any, value: string | null) => {
  if (!value) return true
  return emailPattern.test(value) || new Error('请输入有效的邮箱地址')
}

const rules = {
  userName: [
    {required: true, message: '请输入姓名', trigger: 'blur'},
    {pattern: namePattern, message: '姓名应为2-20个汉字或字母，不能包含数字或特殊符号', trigger: 'blur'}
  ],
  userId: [
    {required: true, message: '请输入学号', trigger: 'blur'},
    {pattern: studentIdPattern, message: '学号必须是10位数字', trigger: 'blur'}
  ],
  academy: {required: true, message: '请选择学院', trigger: 'change'},
  className: [
    {required: true, message: '请输入专业班级', trigger: 'blur'},
    {pattern: classNamePattern, message: '班级名称长度需为2-20个字符', trigger: 'blur'}
  ],
  phoneNum: [
    {required: true, message: '请输入手机号', trigger: 'blur'},
    {pattern: /^1[3-9]\d{9}$/, message: '请输入正确的手机号', trigger: 'blur'}
  ],
  politicalLandscape: {required: true, message: '请选择政治面貌', trigger: 'change'},
  gender: {required: true, message: '请选择性别', trigger: 'change'},
  eMail: {validator: emailValidator, trigger: 'blur'}
}

const passwordRules = {
  newPassword: [
    {required: true, message: '请输入新密码', trigger: 'blur'},
    {min: 6, message: '密码长度至少6位', trigger: 'blur'}
  ],
  confirmPassword: [
    {required: true, message: '请确认密码', trigger: 'blur'},
    {
      validator: (_: any, value: string) => value === passwordForm.value.newPassword,
      message: '两次输入的密码不一致',
      trigger: 'blur'
    }
  ]
}

// --- Table Columns ---
const columns = [
  {title: '姓名', key: 'userName', width: 100, fixed: 'left'},
  {title: '学号', key: 'userId', width: 120},
  {title: '学院', key: 'academy', width: 180, ellipsis: {tooltip: true}},
  {title: '专业', key: 'className', width: 140, ellipsis: {tooltip: true}},
  {title: '手机', key: 'phoneNum', width: 130},
  {
    title: '面貌',
    key: 'politicalLandscape',
    width: 100,
    render(row: MemberVO) {
      let type = 'default';
      if (row.politicalLandscape === '中共党员') type = 'error';
      if (row.politicalLandscape === '共青团员') type = 'info';
      return h(NTag, {
        type: type as any,
        size: 'small',
        bordered: false,
        round: true
      }, {default: () => row.politicalLandscape});
    }
  },
  {title: '性别', key: 'gender', width: 70},
  {
    title: '操作',
    key: 'actions',
    width: 180,
    render(row: MemberVO) {
      // Using standard HTML/Tailwind buttons via h function for cleaner look instead of NButton
      const btnClass = "px-3 py-1 text-xs font-medium rounded-full transition-colors duration-200 mx-1";

      return [
        h('button', {
          class: `${btnClass} text-blue-600 bg-blue-50 hover:bg-blue-100 dark:text-blue-400 dark:bg-blue-900/30 dark:hover:bg-blue-900/50`,
          onClick: () => editMember(row)
        }, '编辑'),
        h('button', {
          class: `${btnClass} text-amber-600 bg-amber-50 hover:bg-amber-100 dark:text-amber-400 dark:bg-amber-900/30 dark:hover:bg-amber-900/50`,
          onClick: () => showPasswordModalFn(row)
        }, '改密'),
        h('button', {
          class: `${btnClass} text-red-600 bg-red-50 hover:bg-red-100 dark:text-red-400 dark:bg-red-900/30 dark:hover:bg-red-900/50`,
          onClick: () => deleteMember(row)
        }, '删除')
      ]
    }
  }
] as TableColumn<MemberVO>[]

const paginationConfig = computed(() => ({
  page: currentPage.value,
  pageSize: pageSize.value,
  showSizePicker: true,
  pageSizes: [10, 20, 30, 50],
  itemCount: totalCount.value,
}))

// --- Chart Data State ---
const yearData = ref<YearCount[]>([])
const collegeData = ref<AcademyCount[]>([])
const gradeData = ref<GradeCount[]>([])
const genderData = ref<GenderCount[]>([])
const politicalData = ref<PoliticalCount[]>([])

// --- Logic ---

const onChange = (page: number) => {
  currentPage.value = page
  fetchMembers()
}

const onUpdatePageSize = (size: number) => {
  pageSize.value = size
  currentPage.value = 1
  fetchMembers()
}

const loadChartData = async () => {
  try {
    loading.value = true
    const [yearResult, collegeResult, gradeResult, genderResult, landscapeResult] = await Promise.all([
      DataCentreService.getYearData(),
      DataCentreService.getCollegeData(),
      DataCentreService.getGradeData(),
      DataCentreService.getGenderData(),
      DataCentreService.getLandscapeData()
    ])
    yearData.value = yearResult
    collegeData.value = collegeResult
    gradeData.value = gradeResult.map(item => ({grade: item.grade, value: item.value}))
    genderData.value = genderResult
    politicalData.value = landscapeResult.map(item => ({type: item.type, value: item.value}))

    if (activeTab.value !== 'memberData') handleTabChange(activeTab.value)
  } catch (error: any) {
    message.error('获取图表数据失败: ' + (error.message || '未知错误'))
  } finally {
    loading.value = false
  }
}

const fetchMembers = async () => {
  memberLoadFailed.value = false
  try {
    loading.value = true
    const response: PaginatedMemberResponse = await MemberQueryService.getAllDataByPage(
        currentPage.value,
        pageSize.value,
        searchTerm.value,
        searchItem.value
    )
    members.value = response.data
    totalCount.value = response.totalCount
  } catch (error: any) {
    memberLoadFailed.value = true
    message.error('获取成员数据出错: ' + (error.message || '未知错误'))
  } finally {
    loading.value = false
  }
}

// Chart Renders (Use system colors for ECharts to match themes later if needed, simple colors for now)
const initChart = (chartRef: HTMLDivElement | null, option: any) => {
  if (chartRef) {
    const chart = trackChart(echarts.getInstanceByDom(chartRef) || echarts.init(chartRef))
    chart.setOption(option)
    return chart
  }
  return null
}

const renderYearChart = () => {
  if (!yearChartRef.value) return
  const isDark = document.documentElement.classList.contains('dark')
  const textColor = isDark ? '#e5e7eb' : '#374151'

  yearChart = initChart(yearChartRef.value, {
    backgroundColor: 'transparent',
    tooltip: {trigger: 'axis'},
    grid: {top: 30, right: 20, bottom: 30, left: 40, containLabel: true},
    xAxis: {type: 'category', data: yearData.value.map(item => item.year), axisLabel: {color: textColor}},
    yAxis: {
      type: 'value',
      splitLine: {lineStyle: {type: 'dashed', color: isDark ? '#374151' : '#e5e7eb'}},
      axisLabel: {color: textColor}
    },
    series: [{
      data: yearData.value.map(item => item.value),
      type: 'line',
      smooth: true,
      symbol: 'circle',
      symbolSize: 8,
      itemStyle: {color: '#007AFF'},
      areaStyle: {
        color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [
          {offset: 0, color: 'rgba(0, 122, 255, 0.5)'},
          {offset: 1, color: 'rgba(0, 122, 255, 0.0)'}
        ])
      }
    }]
  })
}

const renderCollegeChart = () => {
  if (!collegeChartRef.value) return
  const isDark = document.documentElement.classList.contains('dark')
  const textColor = isDark ? '#e5e7eb' : '#374151'

  collegeChart = initChart(collegeChartRef.value, {
    backgroundColor: 'transparent',
    tooltip: {trigger: 'item'},
    legend: {bottom: '0%', textStyle: {color: textColor}},
    series: [{
      type: 'pie',
      radius: ['40%', '70%'],
      center: ['50%', '45%'],
      itemStyle: {borderRadius: 8, borderColor: isDark ? '#1C1C1E' : '#fff', borderWidth: 2},
      data: collegeData.value.map(item => ({name: item.type, value: item.value})),
      emphasis: {itemStyle: {shadowBlur: 10, shadowOffsetX: 0, shadowColor: 'rgba(0, 0, 0, 0.5)'}}
    }]
  })
}

const renderGradeChart = () => {
  if (!gradeChartRef.value) return
  const isDark = document.documentElement.classList.contains('dark')
  const textColor = isDark ? '#e5e7eb' : '#374151'

  gradeChart = initChart(gradeChartRef.value, {
    backgroundColor: 'transparent',
    tooltip: {trigger: 'axis', axisPointer: {type: 'shadow'}},
    grid: {containLabel: true, left: 10, right: 10, bottom: 10, top: 30},
    xAxis: {type: 'category', data: gradeData.value.map(item => item.grade), axisLabel: {color: textColor}},
    yAxis: {type: 'value', show: false},
    series: [{
      data: gradeData.value.map(item => item.value),
      type: 'bar',
      barWidth: '40%',
      itemStyle: {color: '#34C759', borderRadius: [4, 4, 0, 0]},
      label: {show: true, position: 'top', color: textColor}
    }]
  })
}

const renderGenderChart = () => {
  if (!genderChartRef.value) return
  const isDark = document.documentElement.classList.contains('dark')
  const textColor = isDark ? '#e5e7eb' : '#374151'

  genderChart = initChart(genderChartRef.value, {
    backgroundColor: 'transparent',
    tooltip: {trigger: 'item'},
    legend: {bottom: '0%', textStyle: {color: textColor}},
    color: ['#007AFF', '#FF2D55'],
    series: [{
      type: 'pie',
      radius: ['50%', '80%'],
      center: ['50%', '45%'],
      itemStyle: {borderRadius: 8, borderColor: isDark ? '#1C1C1E' : '#fff', borderWidth: 2},
      data: genderData.value.map(item => ({name: item.type, value: item.value}))
    }]
  })
}

const renderPoliticalChart = () => {
  if (!politicalChartRef.value) return
  const isDark = document.documentElement.classList.contains('dark')
  const textColor = isDark ? '#e5e7eb' : '#374151'

  politicalChart = initChart(politicalChartRef.value, {
    backgroundColor: 'transparent',
    tooltip: {trigger: 'axis', axisPointer: {type: 'shadow'}},
    grid: {containLabel: true, left: 10, right: 10, bottom: 10, top: 30},
    xAxis: {type: 'category', data: politicalData.value.map(item => item.type), axisLabel: {color: textColor}},
    yAxis: {type: 'value', show: false},
    series: [{
      data: politicalData.value.map(item => item.value),
      type: 'bar',
      barWidth: '40%',
      itemStyle: {color: '#AF52DE', borderRadius: [4, 4, 0, 0]},
      label: {show: true, position: 'top', color: textColor}
    }]
  })
}

const handleTabChange = (val: string) => {
  activeTab.value = val
  nextTick(() => {
    // Small delay to ensure container is ready
    setTimeout(() => {
      switch (val) {
        case 'yearData':
          renderYearChart();
          break;
        case 'collegeData':
          renderCollegeChart();
          break;
        case 'gradeData':
          renderGradeChart();
          break;
        case 'genderData':
          renderGenderChart();
          break;
        case 'politicalData':
          renderPoliticalChart();
          break;
      }
    }, 50)
  })
}

// --- CRUD Operations ---
const showAddMemberModal = () => {
  editingUserId.value = null
  createPassword.value = ''
  createPasswordConfirm.value = ''
  currentMember.value = {
    identity: '', userName: '', userId: '', academy: '', className: '',
    phoneNum: '', politicalLandscape: '', gender: '',
    joinTime: new Date().toISOString(), eMail: null
  } as MemberVO
  showModal.value = true
}

const editMember = (member: MemberVO) => {
  editingUserId.value = member.userId
  createPassword.value = ''
  createPasswordConfirm.value = ''
  currentMember.value = {...member}
  showModal.value = true
}

const deleteMember = async (member: MemberVO) => {
  dialog.warning({
    title: '确认删除',
    content: `确定要删除成员 ${member.userName} 吗？`,
    positiveText: '确定',
    negativeText: '取消',
    onPositiveClick: async () => {
      try {
        await MemberManagementService.deleteMember(member.userId)
        const index = members.value.findIndex(m => m.userId === member.userId)
        if (index !== -1) {
          members.value.splice(index, 1)
          message.success(`已删除`)
          totalCount.value--
        }
      } catch (error: any) {
        message.error(error.message || '删除失败')
      }
    }
  })
}

const saveMember = async () => {
  formRef.value?.validate(async (errors: any) => {
    if (!errors) {
      try {
        // 只提交后端 StudentUpdateDTO / StudentCreateDTO 接受的字段；
        // identity / joinTime 不在这些 DTO 里，发过去会被静默忽略。
        const basePayload = {
          userId: currentMember.value.userId,
          userName: currentMember.value.userName,
          academy: currentMember.value.academy,
          politicalLandscape: currentMember.value.politicalLandscape,
          gender: currentMember.value.gender,
          className: currentMember.value.className,
          phoneNum: currentMember.value.phoneNum,
          eMail: currentMember.value.eMail
        }
        if (editingUserId.value) {
          // 编辑：以学号为定位键（不能用 identity——同角色成员不止一个）。
          const payload: StudentUpdateDTO = {...basePayload}
          await MemberManagementService.updateMember(payload)
          const index = members.value.findIndex(m => m.userId === payload.userId)
          if (index !== -1) members.value[index] = {...currentMember.value}
          message.success('已更新')
        } else {
          // 新增：走独立创建接口，初始密码由管理员设置。
          if (!createPasswordPattern.test(createPassword.value)) {
            message.error('初始密码至少8个字符，且包含大写字母和数字')
            return
          }
          if (createPassword.value !== createPasswordConfirm.value) {
            message.error('两次输入的初始密码不一致')
            return
          }
          const payload: StudentCreateDTO = {...basePayload, password: createPassword.value}
          const created = await MemberManagementService.createMember(payload)
          message.success(`已创建成员 ${created.userName}（${created.userId}），请将初始密码告知本人`)
          await fetchMembers()
        }
        showModal.value = false
      } catch (error: any) {
        message.error(error.message || '保存失败')
      }
    }
  })
}

const searchMembers = () => {
  currentPage.value = 1
  fetchMembers()
}

// --- Files & Export ---
const triggerFileInput = () => fileInput.value?.click()

const updateMemberUseJson = async (event: Event) => {
  const target = event.target as HTMLInputElement
  const files = target.files
  if (!files || !files.length) return
  try {
    const data = await files[0]?.text().then(x => JSON.parse(x))
    if (!data) throw new Error('Empty data')
    const result = await MemberManagementService.updateManyMembers(data)
    const counts = `新增 ${result.created} 条，更新 ${result.updated} 条，跳过 ${result.skipped} 条，失败 ${result.failed} 条`
    const reasons = result.issues
        .map(issue => `${issue.userId}：${issue.reason}（${issue.kind === 'failed' ? '失败' : '跳过'}）`)
    const detail = reasons.length ? `；${reasons.join('；')}` : ''
    const wrote = result.created + result.updated > 0
    if (!wrote) {
      // 零写入时后端返回失败业务码（HTTP 400），同样不能提示成功。
      message.error(`导入失败：未写入任何成员（${counts}）${detail}`)
    } else if (result.success) {
      message.success(`数据导入完成：${counts}${detail}`)
    } else {
      message.error(`导入未完全成功（${counts}）${detail}`)
    }
    await fetchMembers()
  } catch (e: any) {
    message.error(e?.message ? `导入失败：${e.message}` : '导入失败')
  } finally {
    // 允许重复选择同一个文件时仍然触发 change。
    target.value = ''
  }
}

// 两种导出模式：normal = 数据库全部成员；school = 仅在校成员（学号前两位晚于 本年-4）
const handleDownloadSelect = async (key: string) => {
  const inSchoolOnly = key.startsWith('school:')
  const format = key.endsWith('json') ? 'json' : 'csv'
  const allMembers = await MemberQueryService.getAllData();
  const list = inSchoolOnly ? filterInSchool(allMembers) : allMembers
  const suffix = inSchoolOnly ? '-在校成员' : ''
  if (format === 'json') {
    const blob = new Blob([JSON.stringify(list, null, 2)], {type: 'application/json'})
    downloadBlob(blob, `members${suffix}.json`)
  } else {
    const headers = ['姓名', '学号', '学院', '专业班级', '手机号', '政治面貌', '性别']
    const keys = ['userName', 'userId', 'academy', 'className', 'phoneNum', 'politicalLandscape', 'gender']
    let csv = '\uFEFF' + headers.join(',') + '\n'
    list.forEach(m => {
      csv += keys.map(k => `"${(m as any)[k] || ''}"`).join(',') + '\n'
    })
    downloadBlob(new Blob([csv], {type: 'text/csv'}), `members${suffix}.csv`)
  }
  message.success('导出成功')
}

const downloadBlob = (blob: Blob, filename: string) => {
  const url = URL.createObjectURL(blob)
  const link = document.createElement('a')
  link.href = url
  link.download = filename
  link.click()
  URL.revokeObjectURL(url)
}

// 下载最近一次已成功上传的数据库备份（不在网页触发新的备份）
const downloadLatestDatabaseBackup = async () => {
  if (backupDownloading.value) return
  backupDownloading.value = true
  try {
    const info = await AdminBackupService.getLatestDownloadUrl()
    if (!info?.downloadUrl) {
      message.warning('暂无可下载的数据库备份')
      return
    }

    const link = document.createElement('a')
    link.href = info.downloadUrl
    link.rel = 'noopener'
    document.body.appendChild(link)
    link.click()
    link.remove()

    message.success(`已开始下载 ${info.fileName}`)
  } catch (e: any) {
    message.error(e?.message || '下载数据库备份失败')
  } finally {
    backupDownloading.value = false
  }
}

// --- Password ---
const showPasswordModalFn = (member: MemberVO) => {
  currentMember.value = {...member}
  passwordForm.value = {newPassword: '', confirmPassword: ''}
  showPasswordModal.value = true
}

const changePassword = async () => {
  passwordFormRef.value?.validate(async (errors: any) => {
    if (!errors) {
      try {
        await MemberManagementService.resetMemberPassword(currentMember.value.userId, passwordForm.value.newPassword)
        message.success('密码已重置')
        showPasswordModal.value = false
      } catch (e: any) {
        message.error(e.message)
      }
    }
  })
}

// --- Lifecycle ---
const handleResize = () => {
  if (yearChart) yearChart.resize()
  if (collegeChart) collegeChart.resize()
  if (gradeChart) gradeChart.resize()
  if (genderChart) genderChart.resize()
  if (politicalChart) politicalChart.resize()
}

onMounted(() => {
  fetchMembers()
  fetchAcademyOptions()
  loadChartData()
  loadBackupStatus()
  window.addEventListener('resize', handleResize)

  layoutStore.setPageHeader('成员中心', '管理社团成员信息与数据可视化')
  layoutStore.setShowPageActions(true)

  // Apple-style Action Bar
  const ActionsComponent = defineComponent({
    setup() {
      return () => h('div', {class: 'flex items-center gap-3'}, [
        canDownloadBackup.value ? h('button', {
          class: 'bg-white dark:bg-[#2C2C2E] text-[#1d1d1f] dark:text-white font-medium rounded-full border border-gray-200 dark:border-gray-700 hover:bg-gray-50 dark:hover:bg-[#3A3A3C] transition-all duration-200 active:scale-95 disabled:opacity-60 disabled:cursor-not-allowed flex items-center justify-center h-9 px-4 text-[14px]',
          disabled: backupDownloading.value,
          onClick: downloadLatestDatabaseBackup
        }, [
          h(Icon, {
            icon: backupDownloading.value ? 'loader-circle' : 'server',
            spin: backupDownloading.value,
            class: 'w-5 h-5 mr-1'
          }),
          '数据库备份'
        ]) : null,

        h('button', {
          class: 'bg-white dark:bg-[#2C2C2E] text-[#1d1d1f] dark:text-white font-medium rounded-full border border-gray-200 dark:border-gray-700 hover:bg-gray-50 dark:hover:bg-[#3A3A3C] transition-all duration-200 active:scale-95 flex items-center justify-center h-9 px-4 text-[14px]',
          onClick: () => dropdownOpen.value = !dropdownOpen.value
        }, [
          h(Icon, {icon: 'download', class: 'w-5 h-5 mr-1'}),
          '导出'
        ]),

        // Dropdown menu (manual implementation for style control)
        dropdownOpen.value ? h('div', {class: 'absolute top-12 right-0 w-44 bg-white/90 dark:bg-[#2C2C2E]/90 backdrop-blur-xl rounded-xl shadow-[0_8px_24px_rgba(0,0,0,0.12)] border border-white/20 dark:border-white/10 p-1 z-50 flex flex-col animate-in fade-in zoom-in-95 duration-200 origin-top-right'}, [
          h('button', {
            class: 'text-left px-3 py-2 text-sm rounded-lg hover:bg-black/5 dark:hover:bg-white/10 transition-colors',
            onClick: () => {
              handleDownloadSelect('csv');
              dropdownOpen.value = false
            }
          }, '导出 CSV'),
          h('button', {
            class: 'text-left px-3 py-2 text-sm rounded-lg hover:bg-black/5 dark:hover:bg-white/10 transition-colors',
            onClick: () => {
              handleDownloadSelect('json');
              dropdownOpen.value = false
            }
          }, '导出 JSON'),
          h('div', {class: 'my-1 border-t border-black/5 dark:border-white/10'}),
          h('button', {
            class: 'text-left px-3 py-2 text-sm rounded-lg hover:bg-black/5 dark:hover:bg-white/10 transition-colors',
            onClick: () => {
              handleDownloadSelect('school:csv');
              dropdownOpen.value = false
            }
          }, '在校成员 CSV'),
          h('button', {
            class: 'text-left px-3 py-2 text-sm rounded-lg hover:bg-black/5 dark:hover:bg-white/10 transition-colors',
            onClick: () => {
              handleDownloadSelect('school:json');
              dropdownOpen.value = false
            }
          }, '在校成员 JSON')
        ]) : null,

        h('button', {
          class: 'bg-white dark:bg-[#2C2C2E] text-[#1d1d1f] dark:text-white font-medium rounded-full border border-gray-200 dark:border-gray-700 hover:bg-gray-50 dark:hover:bg-[#3A3A3C] transition-all duration-200 active:scale-95 flex items-center justify-center h-9 px-4 text-[14px]',
          onClick: triggerFileInput
        }, [
          h(Icon, {icon: 'cloud-upload', class: 'w-5 h-5 mr-1'}),
          '导入'
        ]),

        h('button', {
          class: 'bg-[#007AFF] hover:bg-[#0062CC] text-white font-medium rounded-full transition-all duration-200 shadow-sm active:scale-95 flex items-center justify-center h-9 px-4 text-[14px]',
          onClick: showAddMemberModal
        }, [
          h(Icon, {icon: 'plus', class: 'w-5 h-5 mr-1'}),
          '添加成员'
        ])
      ])
    }
  })

  layoutStore.setActionsComponent(ActionsComponent)
})

onBeforeUnmount(() => {
  layoutStore.clearPageHeader()
  window.removeEventListener('resize', handleResize)
})
</script>

<template>
  <!-- Global Background Container -->
  <div
      class="admin-page min-h-screen bg-[#F5F5F7] dark:bg-[#000000] pb-10 transition-colors duration-300 text-[15px] text-[#1d1d1f] dark:text-[#f5f5f7]">

    <input ref="fileInput" type="file" accept=".json" @change="updateMemberUseJson" class="hidden"/>

    <div class="max-w-[1400px] mx-auto px-4 sm:px-6 lg:px-8 py-6">

      <p v-if="backupNotice" class="mb-3 text-[13px]"
         :class="backupNotice.warning ? 'text-red-600 dark:text-red-400 font-medium' : 'text-gray-500 dark:text-gray-400'"
         :role="backupNotice.warning ? 'alert' : undefined">{{ backupNotice.text }}</p>

      <!-- iOS Segmented Control (Tabs) -->
      <div class="flex justify-start mb-5">
        <div
            class="bg-[#E3E3E8] dark:bg-[#1C1C1E] p-1 rounded-xl inline-flex gap-1 shadow-inner overflow-x-auto max-w-full scrollbar-hide">
          <button
              v-for="tab in tabs"
              :key="tab.value"
              @click="handleTabChange(tab.value)"
              class="relative px-4 py-1.5 rounded-[9px] text-sm font-medium transition-all duration-300 ease-out whitespace-nowrap flex items-center gap-2"
              :class="activeTab === tab.value ? 'bg-white dark:bg-[#636366] shadow-[0_1px_2px_rgba(0,0,0,0.12)] text-black dark:text-white' : 'text-gray-500 dark:text-gray-400 hover:text-gray-700 dark:hover:text-gray-200'"
          >
            <Icon :icon="tab.icon" class="text-lg opacity-80"/>
            {{ tab.label }}
          </button>
        </div>
      </div>

      <!-- Content Area -->
      <div v-show="activeTab === 'memberData'" class="space-y-4">
        <!-- Tool Bar (Search) -->
        <AdminToolbar label="筛选成员" class="member-filters p-3 flex flex-col md:flex-row items-center gap-2 rounded-2xl">
          <div class="w-full md:w-48">
            <!-- Using Naive UI but scoped styling wrapper for visual consistency -->
            <n-select
                v-model:value="searchItem"
                :options="searchItems"
                class="custom-select"
            />
          </div>

          <div class="flex-1 w-full relative group">
            <div class="absolute inset-y-0 left-3 flex items-center pointer-events-none text-gray-400">
              <Icon icon="search" class="w-5 h-5"/>
            </div>
            <n-input
                v-model:value="searchTerm"
                placeholder="输入关键词，按回车搜索"
                aria-label="搜索成员"
                class="custom-input pl-8"
                @keyup.enter="searchMembers"
            />
          </div>

          <div class="hidden md:flex items-center px-4 text-sm text-gray-500">
            <span class="mr-2">共</span>
            <span class="font-semibold text-black dark:text-white text-lg">{{ totalCount }}</span>
            <span class="ml-2">人</span>
          </div>

          <button @click="searchMembers" class="ios-btn-primary w-full md:w-auto px-6 py-2 !rounded-xl">
            搜索
          </button>
          <button v-if="searchTerm" class="ios-btn-secondary shrink-0" @click="searchTerm = ''; searchMembers()">清除搜索</button>
        </AdminToolbar>

        <p class="text-sm text-gray-500 dark:text-gray-400">成员名册 · 共 {{ totalCount }} 人<span v-if="searchTerm"> · 当前搜索：{{ searchTerm }}</span></p>
        <!-- Table Card -->
        <AdminSurface
            class="bg-white dark:bg-[#1C1C1E] rounded-2xl shadow-sm border border-black/5 dark:border-white/5 overflow-hidden transition-colors">
          <AdminState v-if="memberLoadFailed" kind="error" title="无法读取成员名册"><button class="admin-retry" @click="fetchMembers">重新加载</button></AdminState>
          <div v-else class="min-h-[500px]">
            <n-data-table
                remote
                :columns="columns"
                :data="members"
                :pagination="paginationConfig"
                @update:page="onChange"
                @update:page-size="onUpdatePageSize"
                :bordered="false"
                :loading="loading"
                :single-line="true"
                size="medium"
                class="ios-table mb-2"
            />
          </div>
        </AdminSurface>
      </div>

      <!-- Chart Views (Grid Layout) -->
      <div v-show="activeTab !== 'memberData'"
           class="grid grid-cols-1 md:grid-cols-1 gap-6 animate-in fade-in duration-500 slide-in-from-bottom-4">
        <AdminSurface
            class="bg-white dark:bg-[#1C1C1E] p-6 rounded-3xl shadow-[0_4px_20px_rgba(0,0,0,0.04)] border border-black/5 dark:border-white/5">
          <!-- Chart Header -->
          <div class="flex items-center justify-between mb-6">
            <h3 class="text-xl font-bold tracking-tight">
              {{ tabs.find(t => t.value === activeTab)?.label }}
            </h3>
            <div class="p-2 bg-gray-100 dark:bg-gray-800 rounded-full">
              <Icon :icon="tabs.find(t => t.value === activeTab)?.icon || ''" morph class="w-6 h-6 text-gray-500"/>
            </div>
          </div>

          <!-- Chart Containers -->
          <div class="h-[400px] w-full relative">
            <div v-if="loading" class="absolute inset-0 flex items-center justify-center backdrop-blur-sm z-10">
              <Icon icon="loader" spin class="w-10 h-10 text-blue-500"/>
            </div>

            <div v-show="activeTab === 'yearData'" ref="yearChartRef" class="h-full w-full"/>
            <div v-show="activeTab === 'collegeData'" ref="collegeChartRef" class="h-full w-full"/>
            <div v-show="activeTab === 'gradeData'" ref="gradeChartRef" class="h-full w-full"/>
            <div v-show="activeTab === 'genderData'" ref="genderChartRef" class="h-full w-full"/>
            <div v-show="activeTab === 'politicalData'" ref="politicalChartRef" class="h-full w-full"/>
          </div>
        </AdminSurface>
      </div>

    </div>

    <!-- Modals (Customized Presets) -->
    <NDrawer v-model:show="showModal" :width="'min(32rem, 100vw)'" placement="right">
      <NDrawerContent class="admin-theme" :title="editingUserId ? '编辑成员' : '添加成员'" closable>
      <n-form :model="currentMember" :rules="rules" ref="formRef" label-placement="left" label-width="auto"
              require-mark-placement="right-hanging">
        <div class="grid grid-cols-1 gap-4 py-2">
          <n-form-item label="姓名" path="userName">
            <n-input v-model:value="currentMember.userName" class="custom-input" placeholder="姓名"/>
          </n-form-item>
          <n-form-item label="学号" path="userId">
            <n-input v-model:value="currentMember.userId" class="custom-input" placeholder="10位学号"
                     :disabled="!!editingUserId"/>
          </n-form-item>
          <template v-if="!editingUserId">
            <n-form-item label="初始密码">
              <n-input v-model:value="createPassword" type="password" show-password-on="click"
                       class="custom-input" placeholder="至少8位，含大写字母和数字"/>
            </n-form-item>
            <n-form-item label="确认密码">
              <n-input v-model:value="createPasswordConfirm" type="password" show-password-on="click"
                       class="custom-input" placeholder="再次输入初始密码"/>
            </n-form-item>
            <p class="text-xs text-gray-500 dark:text-gray-400 -mt-2">
              新增成功后请把学号和初始密码告知本人；初始密码不会在响应中回传。
            </p>
          </template>
          <n-form-item label="学院" path="academy">
            <n-select v-model:value="currentMember.academy" :options="academyOptions" filterable class="custom-select"/>
          </n-form-item>
          <n-form-item label="班级" path="className">
            <n-input v-model:value="currentMember.className" class="custom-input" placeholder="如: 计科2301"/>
          </n-form-item>
          <n-form-item label="手机" path="phoneNum">
            <n-input v-model:value="currentMember.phoneNum" class="custom-input"/>
          </n-form-item>
          <n-form-item label="面貌" path="politicalLandscape">
            <n-select v-model:value="currentMember.politicalLandscape" :options="politicalLandscapeOptions"
                      class="custom-select"/>
          </n-form-item>
          <n-form-item label="性别" path="gender">
            <n-radio-group v-model:value="currentMember.gender">
              <n-space>
                <n-radio v-for="g in genderOptions" :key="g" :value="g">{{ g }}</n-radio>
              </n-space>
            </n-radio-group>
          </n-form-item>
          <n-form-item label="邮箱" path="eMail">
            <n-input v-model:value="currentMember.eMail" class="custom-input"/>
          </n-form-item>
        </div>
      </n-form>
      <template #footer>
        <div class="flex justify-end gap-3">
          <button class="ios-btn-secondary px-6" @click="showModal = false">取消</button>
          <button class="ios-btn-primary px-6" @click="saveMember">保存</button>
        </div>
      </template>
      </NDrawerContent>
    </NDrawer>

    <AdminModal v-model:show="showPasswordModal"  class="custom-modal" style="--admin-modal-width: 28rem" title="重置密码">
      <n-form :model="passwordForm" :rules="passwordRules" ref="passwordFormRef" class="py-4">
        <div class="bg-gray-50 dark:bg-white/5 p-4 rounded-xl mb-4">
          <p class="text-xs text-gray-500 mb-1">正在为以下用户修改密码:</p>
          <p class="font-medium">{{ currentMember.userName }} ({{ currentMember.userId }})</p>
        </div>
        <n-form-item label="新密码" path="newPassword">
          <n-input v-model:value="passwordForm.newPassword" type="password" show-password-on="click"
                   class="custom-input"/>
        </n-form-item>
        <n-form-item label="确认密码" path="confirmPassword">
          <n-input v-model:value="passwordForm.confirmPassword" type="password" show-password-on="click"
                   class="custom-input"/>
        </n-form-item>
      </n-form>
      <template #footer>
        <div class="flex justify-end gap-3">
          <button class="ios-btn-secondary px-6" @click="showPasswordModal = false">取消</button>
          <button class="ios-btn-primary px-6 bg-amber-500 hover:bg-amber-600" @click="changePassword">确认重置</button>
        </div>
      </template>
    </AdminModal>

  </div>
</template>

<style scoped>
/* === Apple Style Components === */

/* Glassmorphism panel helpers */
.glass-panel {
  background: rgba(255, 255, 255, 0.7);
  backdrop-filter: blur(20px);
  /* border: 1px solid rgba(0,0,0,0.05); */
}

.dark .glass-panel {

  border-color: rgba(255, 255, 255, 0.1);
}

/* iOS Button Styles */
.ios-btn-primary {
  background-color: var(--admin-primary-fill);
  color: white;
  font-weight: 600;
  border-radius: 9999px;
  transition: all 200ms cubic-bezier(0.4, 0, 0.2, 1);
  box-shadow: none;
  display: flex;
  align-items: center;
  justify-content: center;
  height: 2.25rem;
  padding-left: 1rem;
  padding-right: 1rem;
  font-size: 14px;
}

.ios-btn-primary:hover {
  background-color: #0062CC;
}

.ios-btn-primary:active {
  transform: scale(0.95);
}

.ios-btn-secondary {
  background-color: white;
  color: #1d1d1f;
  font-weight: 600;
  border-radius: 9999px;
  border: 1px solid #e5e7eb;
  transition: all 200ms cubic-bezier(0.4, 0, 0.2, 1);
  display: flex;
  align-items: center;
  justify-content: center;
  height: 2.25rem;
  padding-left: 1rem;
  padding-right: 1rem;
  font-size: 14px;
}

.ios-btn-secondary:hover {
  background-color: #f9fafb;
}

.ios-btn-secondary:active {
  transform: scale(0.95);
}

.dark .ios-btn-secondary {
  background-color: #2C2C2E;
  color: white;
  border-color: #374151;
}

.dark .ios-btn-secondary:hover {
  background-color: #3A3A3C;
}

/* Hide Scrollbar */
.scrollbar-hide::-webkit-scrollbar {
  display: none;
}

.scrollbar-hide {
  -ms-overflow-style: none;
  scrollbar-width: none;
}

/* Naive UI Overrides for iOS Look */

/* Modal Styling */

/* Input & Select Styling Overrides */
:deep(.n-input .n-input__border),
:deep(.n-input:hover .n-input__border),
:deep(.n-input.n-input--focus .n-input__border) {
  border: 1px solid transparent !important;
  box-shadow: none !important;
}

:deep(.n-input) {
  background-color: rgba(118, 118, 128, 0.12) !important; /* iOS Search Bar Gray */
  border-radius: 10px !important;
}

:deep(.dark) .n-input {
  background-color: rgba(118, 118, 128, 0.24) !important;
}

:deep(.n-base-selection) {
  background-color: rgba(118, 118, 128, 0.12) !important;
  border-color: transparent !important;
  border-radius: 10px !important;
  --n-border-active: transparent !important;
  --n-box-shadow-active: none !important;
  --n-box-shadow-focus: none !important;
}

:deep(.dark) .n-base-selection {
  background-color: rgba(118, 118, 128, 0.24) !important;
}

/* Table Styling */
:deep(.ios-table .n-data-table-th) {
  background-color: transparent !important;
  border-bottom: 1px solid rgba(0, 0, 0, 0.05) !important;
  font-weight: 600;
  color: #86868b;
}

:deep(.dark) .ios-table .n-data-table-th {
  border-bottom: 1px solid rgba(255, 255, 255, 0.1) !important;
  color: #98989d;
}

:deep(.ios-table .n-data-table-td) {
  background-color: transparent !important;
  border-bottom: 1px solid rgba(0, 0, 0, 0.05) !important;
}

:deep(.dark) .ios-table .n-data-table-td {
  border-bottom: 1px solid rgba(255, 255, 255, 0.05) !important;
}

:deep(.n-data-table:not(.n-data-table--single-line) .n-data-table-td) {
  padding: 16px 12px;
}


.member-filters { background: var(--admin-surface); border: 1px solid var(--admin-border); border-radius: 1rem; }
.ios-btn-primary, .ios-btn-secondary { border-radius: .625rem; }
.ios-btn-primary { background: var(--admin-primary-fill); }
:deep(.ios-table .n-data-table-th) { font-size: .75rem; font-weight: 600; }
:deep(.ios-table .n-data-table-td) { padding-top: 1rem; padding-bottom: 1rem; }
</style>
