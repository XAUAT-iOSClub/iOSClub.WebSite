<template>
  <!-- 页面容器：类 iOS 设置背景 -->
  <div class="admin-page profile-page min-h-screen bg-[#F2F2F7] dark:bg-[#000000] transition-colors duration-300 pb-20">

    <!-- 内容区域 -->
    <div class="profile-content">

      <!-- 骨架屏加载状态 -->
      <div v-if="loading" class="animate-pulse space-y-6">
        <div class="h-32 w-32 bg-gray-300 dark:bg-gray-800 rounded-full mx-auto"></div>
        <div class="h-8 w-48 bg-gray-300 dark:bg-gray-800 rounded mx-auto"></div>
        <div class="bg-white dark:bg-[#1C1C1E] rounded-xl h-64 w-full"></div>
      </div>

      <!-- 真实内容 -->
      <AdminState v-else-if="loadFailed" kind="error" title="无法读取个人资料" description="请重试，您的资料尚未加载。"><button class="admin-retry" @click="fetchUserInfo">重新加载</button></AdminState>
      <div v-else class="profile-sections">

        <!-- 头部：头像与身份 -->
        <div class="profile-summary">
          <div class="profile-avatar" aria-hidden="true"><span>{{ userInfo.userName ? userInfo.userName[0] : 'U' }}</span></div>
          <div class="min-w-0">
            <h1 class="text-2xl font-bold text-gray-900 dark:text-white tracking-tight">
              {{ userInfo.userName || '未命名' }}
            </h1>
            <p class="profile-identity">
              {{ identityMap[userInfo.identity] || '成员' }} · {{ userInfo.userId || '无学号' }}
            </p>
          </div>
        </div>

        <!-- 表单区域 -->
        <n-form
            :model="userInfo"
            :rules="rules"
            ref="formRef"
            :show-label="false"
            :show-require-mark="false"
            class="profile-form"
        >

          <!-- 分组 1: 基本资料 -->
          <section>
            <h3 class="pl-4 mb-2 text-xs font-semibold text-gray-500 uppercase tracking-wider">
              基本资料
            </h3>
            <AdminSurface
                class="profile-group overflow-hidden">

              <!-- 姓名 -->
              <div class="group-row">
                <div class="row-label">
                  <Icon icon="user" class="text-blue-500 mr-2"/>
                  姓名
                </div>
                <div class="row-content">
                  <n-form-item path="userName" class="w-full !m-0 !p-0">
                    <n-input
                        v-model:value="userInfo.userName" :input-props="{ 'aria-label': '姓名' }"
                        placeholder="你的名字"
                        class="apple-input"
                        :bordered="false"
                    />
                  </n-form-item>
                </div>
              </div>
              <div class="separator"></div>

              <!-- 性别 -->
              <div class="group-row">
                <div class="row-label">
                  <Icon icon="users" class="text-blue-500 mr-2"/>
                  性别
                </div>
                <div class="row-content justify-end">
                  <n-form-item path="gender" class="!m-0 !p-0">
                    <div class="flex bg-gray-100 dark:bg-gray-800 rounded-lg p-0.5">
                      <button
                          v-for="g in genderOptions"
                          :key="g"
                          :aria-pressed="userInfo.gender === g"
                          type="button"
                          @click="userInfo.gender = g"
                          class="px-4 py-1.5 text-sm rounded-md transition-all duration-200"
                          :class="userInfo.gender === g
                           ? 'bg-white dark:bg-gray-600 text-black dark:text-white shadow-sm'
                           : 'text-gray-500 hover:text-gray-700 dark:text-gray-400'"
                      >
                        {{ g }}
                      </button>
                    </div>
                  </n-form-item>
                </div>
              </div>
              <div class="separator"></div>

              <!-- 政治面貌 -->
              <div class="group-row">
                <div class="row-label">
                  <Icon icon="flag" class="text-blue-500 mr-2"/>
                  政治面貌
                </div>
                <div class="row-content">
                  <n-form-item path="politicalLandscape" class="w-full !m-0 !p-0">
                    <n-select
                        v-model:value="userInfo.politicalLandscape"
                        :options="politicalLandscapeOptions"
                        placeholder="选择面貌"
                        class="apple-select"
                        :bordered="false"
                    />
                  </n-form-item>
                </div>
              </div>
            </AdminSurface>
            <p class="pl-4 mt-2 text-xs text-gray-400">请保持您的基本信息真实有效。</p>
          </section>

          <!-- 分组 2: 学籍信息 -->
          <section>
            <h3 class="pl-4 mb-2 text-xs font-semibold text-gray-500 uppercase tracking-wider">
              学籍信息
            </h3>
            <AdminSurface
                class="profile-group overflow-hidden">

              <!-- 学号 -->
              <div class="group-row">
                <div class="row-label">
                  <Icon icon="hash" class="text-orange-500 mr-2"/>
                  学号
                </div>
                <div class="row-content">
                  <n-form-item path="userId" class="w-full !m-0 !p-0">
                    <n-input
                        v-model:value="userInfo.userId" :input-props="{ 'aria-label': '学号' }"
                        placeholder="10位学号"
                        class="apple-input"
                        :bordered="false"
                        :disabled="true"
                    />
                  </n-form-item>
                  <Icon icon="lock" class="text-gray-400 ml-2 w-4 h-4"/>
                </div>
              </div>
              <div class="separator"></div>

              <!-- 学院 -->
              <div class="group-row">
                <div class="row-label">
                  <Icon icon="graduation-cap" class="text-orange-500 mr-2"/>
                  学院
                </div>
                <div class="row-content">
                  <n-form-item path="academy" class="w-full !m-0 !p-0">
                    <n-select
                        v-model:value="userInfo.academy"
                        :options="academyOptions"
                        placeholder="所在学院"
                        filterable
                        class="apple-select"
                        :bordered="false"
                    />
                  </n-form-item>
                </div>
              </div>
              <div class="separator"></div>

              <!-- 班级 -->
              <div class="group-row">
                <div class="row-label">
                  <Icon icon="book-open" class="text-orange-500 mr-2"/>
                  班级
                </div>
                <div class="row-content">
                  <n-form-item path="className" class="w-full !m-0 !p-0">
                    <n-input
                        v-model:value="userInfo.className" :input-props="{ 'aria-label': '班级' }"
                        placeholder="例：计科2101"
                        class="apple-input"
                        :bordered="false"
                    />
                  </n-form-item>
                </div>
              </div>

            </AdminSurface>
          </section>

          <!-- 分组 3: 联系方式 -->
          <section>
            <h3 class="pl-4 mb-2 text-xs font-semibold text-gray-500 uppercase tracking-wider">
              联系方式
            </h3>
            <AdminSurface
                class="profile-group overflow-hidden">

              <!-- 手机 -->
              <div class="group-row">
                <div class="row-label">
                  <Icon icon="phone" class="text-green-500 mr-2"/>
                  手机
                </div>
                <div class="row-content">
                  <n-form-item path="phoneNum" class="w-full !m-0 !p-0">
                    <n-input
                        v-model:value="userInfo.phoneNum" :input-props="{ 'aria-label': '手机' }"
                        placeholder="联系电话"
                        class="apple-input"
                        :bordered="false"
                    />
                  </n-form-item>
                </div>
              </div>
              <div class="separator"></div>

              <!-- 邮箱 -->
              <div class="group-row">
                <div class="row-label">
                  <Icon icon="mail" class="text-green-500 mr-2"/>
                  邮箱
                </div>
                <div class="row-content">
                  <n-form-item path="eMail" class="w-full !m-0 !p-0">
                    <n-input
                        v-model:value="userInfo.eMail" :input-props="{ 'aria-label': '邮箱' }"
                        placeholder="电子邮箱"
                        class="apple-input"
                        :bordered="false"
                    />
                  </n-form-item>
                </div>
              </div>

            </AdminSurface>
          </section>

          <section class="profile-security">
            <h3>账号安全</h3>
            <button type="button" class="profile-security-action" @click="handlePasswordSubmit">
              <span>修改密码</span><Icon icon="chevron-right" :size="16" />
            </button>
          </section>
          <div v-if="isDirty" class="profile-save-bar" role="status">
            <span>{{ confirmLoading ? '正在保存资料…' : '有未保存的更改' }}</span>
            <div class="flex gap-2">
              <button type="button" class="admin-retry" :disabled="confirmLoading" @click="resetChanges">取消更改</button>
              <button type="button" class="profile-save" :disabled="confirmLoading" @click="handleSubmit">{{ confirmLoading ? '保存中…' : '保存资料' }}</button>
            </div>
          </div>

        </n-form>
      </div>
    </div>

    <!-- 密码修改对话框 -->
    <AdminModal v-model:show="showPasswordModal"  title="修改密码"
             :style="{ width: '90%', maxWidth: '450px', borderRadius: '16px' }">
      <div class="space-y-4 pt-2">
        <n-form :model="passwordForm" :rules="passwordRules" ref="passwordFormRef">
          <div class="bg-gray-50 dark:bg-black/20 rounded-xl p-1 space-y-3">
            <n-form-item path="oldPassword" label="旧密码" :show-label="false">
              <n-input
                  v-model:value="passwordForm.oldPassword"
                  type="password"
                  show-password-on="click"
                  placeholder="当前使用的密码"
                  class="rounded-lg"
              />
            </n-form-item>
            <n-form-item path="newPassword" label="新密码" :show-label="false">
              <n-input
                  v-model:value="passwordForm.newPassword"
                  type="password"
                  show-password-on="click"
                  placeholder="至少 6 位字符"
                  class="rounded-lg"
              />
            </n-form-item>
            <n-form-item path="confirmPassword" label="确认密码" :show-label="false">
              <n-input
                  v-model:value="passwordForm.confirmPassword"
                  type="password"
                  show-password-on="click"
                  placeholder="再次输入新密码"
                  class="rounded-lg"
              />
            </n-form-item>
          </div>
        </n-form>
        <div class="flex justify-end gap-3 mt-4">
          <button @click="showPasswordModal = false" class="px-4 py-2 text-gray-500">取消</button>
          <button @click="confirmPasswordChange"
                  class="px-6 py-2 bg-blue-500 text-white rounded-lg hover:bg-blue-600 transition-colors">
            确认修改
          </button>
        </div>
      </div>
    </AdminModal>
  </div>
</template>

<script setup lang="ts">
import AdminState from '@/components/admin/AdminState.vue'
import { onBeforeRouteLeave, useRouter } from 'vue-router'
import AdminSurface from '@/components/admin/AdminSurface.vue'
import AdminModal from '@/components/admin/AdminModal.vue'
import {ref, reactive, computed, onMounted, onBeforeUnmount} from 'vue';
import {useMessage, NForm, NFormItem, NInput, NSelect} from 'naive-ui';
import Icon from '@/components/Icon.vue'
import {useAuthorizationStore} from '../stores/Authorization';
import {UserService} from '../services/UserService';
import {AuthService} from '../services/AuthService';
import {InfoService} from '../services/InfoService';
import type {MemberVO, StudentUpdateDTO} from '../models';
import {useLayoutStore} from '../stores/LayoutStore';

const message = useMessage();
const router = useRouter();
const authorizationStore = useAuthorizationStore();
const layoutStore = useLayoutStore();

const loading = ref(true);
const confirmLoading = ref(false);
const loadFailed = ref(false);
const savedProfile = ref<MemberVO | null>(null);
const formRef = ref<InstanceType<typeof NForm> | null>(null);

// 身份映射
const identityMap: Record<string, string> = {
  'Founder': '创始人',
  'President': '社长',
  'Minister': '部长',
  'Department': '部员',
  'Member': '成员'
};

const genderOptions = ['男', '女'];
const politicalLandscapeOptions = ['群众', '共青团员', '中共党员', '中共预备党员'].map(i => ({label: i, value: i}));
const academyOptions = ref<{ label: string; value: string }[]>([]);

const fetchAcademyOptions = async () => {
  try {
    const academies = await InfoService.getAcademies();
    academyOptions.value = academies.map(a => ({label: a, value: a}));
  } catch (error: any) {
    message.error(error.message || '获取学院列表失败');
  }
};

// 密码相关
const showPasswordModal = ref(false);
const passwordLoading = ref(false);
const passwordFormRef = ref<InstanceType<typeof NForm> | null>(null);
const passwordForm = reactive({oldPassword: '', newPassword: '', confirmPassword: ''});

const passwordRules = {
  oldPassword: {required: true, message: '请输入旧密码', trigger: 'blur'},
  newPassword: [{required: true, message: '请输入新密码', trigger: 'blur'}, {
    min: 6,
    message: '至少6位',
    trigger: 'blur'
  }],
  confirmPassword: [
    {required: true, message: '请确认', trigger: 'blur'},
    {validator: (_: any, v: string) => v === passwordForm.newPassword, message: '密码不一致', trigger: 'blur'}
  ]
};

const userInfo = reactive<MemberVO>({
  userName: '', gender: '男', userId: '', academy: '', politicalLandscape: '群众',
  className: '', phoneNum: '', identity: '', joinTime: '', eMail: null
});

const isDirty = computed(() => {
  const saved = savedProfile.value;
  return saved !== null && Object.keys(saved).some(key => Reflect.get(userInfo, key) !== Reflect.get(saved, key));
});
const resetChanges = () => {
  if (savedProfile.value) Object.assign(userInfo, savedProfile.value);
  formRef.value?.restoreValidation();
};
const protectUnload = (event: BeforeUnloadEvent) => {
  if (isDirty.value || confirmLoading.value) { event.preventDefault(); event.returnValue = ''; }
};
onBeforeRouteLeave(() => !confirmLoading.value && (!isDirty.value || window.confirm('资料尚未保存，确定放弃更改并离开吗？')));

// 与后端 StudentUpdateDTO 的 DataAnnotations 保持一致
const namePattern = /^[\p{L}· ]{2,20}$/u
const studentIdPattern = /^\d{10}$/
const classNamePattern = /^.{2,20}$/
const emailPattern = /^[^\s@]+@[^\s@]+\.[^\s@]+$/

// 邮箱非必填：空值放行，只在填了内容时校验格式
const emailValidator = (_rule: any, value: string | null) => {
  if (!value) return true
  return emailPattern.test(value) || new Error('邮箱格式错误')
}

const rules = {
  userName: [
    {required: true, message: '姓名必填', trigger: 'blur'},
    {pattern: namePattern, message: '姓名应为2-20个汉字或字母，不能包含数字或特殊符号', trigger: 'blur'}
  ],
  userId: [
    {required: true, message: '学号必填', trigger: 'blur'},
    {pattern: studentIdPattern, message: '学号必须是10位数字', trigger: 'blur'}
  ],
  academy: {required: true, message: '必选', trigger: 'blur'},
  className: [
    {required: true, message: '必填', trigger: 'blur'},
    {pattern: classNamePattern, message: '班级名称长度需为2-20个字符', trigger: 'blur'}
  ],
  phoneNum: [{required: true, pattern: /^1[3-9]\d{9}$/, message: '手机号格式错误', trigger: 'blur'}],
  eMail: [{validator: emailValidator, trigger: 'blur'}]
};

const fetchUserInfo = async () => {
  try {
    loading.value = true;
    loadFailed.value = false;
    const data = await UserService.getUserData();
    Object.assign(userInfo, data);
    savedProfile.value = {...userInfo};
  } catch (error: any) {
    loadFailed.value = true;
    message.error(error.message || '获取失败');
    if (error.message?.includes('认证')) await authorizationStore.logout();
  } finally {
    loading.value = false;
  }
};

const handleSubmit = async () => {
  if (!formRef.value || confirmLoading.value || !isDirty.value) return;
  try {
    await formRef.value.validate();
  } catch {
    message.error('请检查红色标记的字段');
    return;
  }
  await handleConfirm();
};

const handleConfirm = async () => {
  try {
    confirmLoading.value = true;
    // 只提交后端 StudentUpdateDTO 接受的字段，避免把 identity/joinTime 一起发过去。
    const payload: StudentUpdateDTO = {
      userId: userInfo.userId,
      userName: userInfo.userName,
      academy: userInfo.academy,
      politicalLandscape: userInfo.politicalLandscape,
      gender: userInfo.gender,
      className: userInfo.className,
      phoneNum: userInfo.phoneNum,
      eMail: userInfo.eMail
    };
    const submittedProfile = {...userInfo};
    await UserService.updateProfile(payload);
    message.success('已更新');
    savedProfile.value = submittedProfile;
  } catch (error: any) {
    message.error(error.message || '更新失败');
  } finally {
    confirmLoading.value = false;
  }
};

const handlePasswordSubmit = () => showPasswordModal.value = true;

const confirmPasswordChange = async () => {
  passwordFormRef.value?.validate(async (errors) => {
    if (!errors) {
      try {
        passwordLoading.value = true;
        await AuthService.changePassword(userInfo.userId, passwordForm.oldPassword, passwordForm.newPassword);
        message.success('密码已修改，请重新登录');
        showPasswordModal.value = false;
        passwordForm.oldPassword = '';
        passwordForm.newPassword = '';
        passwordForm.confirmPassword = '';
        // 后端改密后会撤销该账号的全部会话，本机令牌也已失效。
        AuthService.clearTokens();
        authorizationStore.syncFromStorage();
        await router.push('/login');
      } catch (e: any) {
        message.error(e.message || '修改失败');
      } finally {
        passwordLoading.value = false;
      }
    }
  });
};

onMounted(() => {
  window.addEventListener('beforeunload', protectUnload);
  fetchUserInfo();
  fetchAcademyOptions();
  layoutStore.setPageHeader('个人信息', '管理您的个人资料');
  layoutStore.setShowPageActions(false);
});

onBeforeUnmount(() => {
  window.removeEventListener('beforeunload', protectUnload);
  layoutStore.clearPageHeader();
});
</script>

<style scoped>
.profile-page { max-width: 50rem !important; }
.profile-content { width: 100%; margin-inline: auto; }
.profile-sections { display: grid; gap: 1.5rem; }
.profile-summary { display: flex; align-items: center; gap: .875rem; padding: .25rem 1rem; }
.profile-avatar { flex: 0 0 3.25rem; height: 3.25rem; display: grid; place-items: center; background: var(--admin-selection); color: var(--admin-accent); border-radius: 50%; font-size: 1.375rem; font-weight: 600; }
.profile-summary h1 { font-size: 1.25rem; font-weight: 600; line-height: 1.3; }
.profile-identity { color: var(--admin-secondary); font-size: .8125rem; margin-top: .25rem; overflow-wrap: anywhere; }
.profile-form { display: grid; gap: 1.5rem; }
.profile-form section > h3, .profile-security h3 { margin: 0 1rem .5rem; color: var(--admin-secondary); font-size: .8125rem; font-weight: 400; letter-spacing: 0; padding: 0; }
.profile-form section > p { color: var(--admin-secondary); margin: .5rem 1rem 0; padding: 0; line-height: 1.4; }
.group-row { display: flex; align-items: center; gap: .75rem; min-height: 3rem; padding: .375rem 1rem; position: relative; }
.row-label { flex: 0 0 6.25rem; display: flex; align-items: center; min-width: 0; color: var(--admin-text); font-size: .9375rem; line-height: 1.4; font-weight: 400; }
.row-label :deep(svg) { flex-shrink: 0; width: 1rem; height: 1rem; }
.row-content { flex: 1; min-width: 0; display: flex; align-items: center; justify-content: flex-end; }
.separator { height: 1px; margin-left: 2.5rem; margin-right: 1rem; background: var(--admin-border); }
.group-row:focus-within { background: var(--admin-selection); }
.row-content :deep(.n-form-item) { width: 100%; display: flex; flex-direction: column; justify-content: center; align-items: stretch; }
.row-content :deep(.n-form-item-blank) { min-height: 2.25rem; justify-content: flex-end; }
.row-content :deep(.n-form-item-feedback-wrapper) { min-height: 0; padding: 0; text-align: right; }
.row-content :deep(.n-form-item-feedback-wrapper:not(:empty)) { padding-top: .125rem; }
.row-content :deep(.n-input) { background: transparent; --n-border: none !important; --n-border-hover: none !important; --n-border-focus: none !important; --n-box-shadow-focus: none !important; }
.row-content :deep(.n-input-wrapper) { padding-inline: 0; }
.row-content :deep(.n-input__input-el), .row-content :deep(.n-input__placeholder) { text-align: right; font-size: .9375rem; color: var(--admin-text); }
.row-content :deep(.n-input__border), .row-content :deep(.n-input__state-border) { display: none; }
.row-content :deep(.n-base-selection) { background: transparent; --n-border: none !important; --n-border-hover: none !important; --n-border-active: none !important; --n-border-focus: none !important; --n-box-shadow-active: none !important; --n-box-shadow-focus: none !important; }
.row-content :deep(.n-base-selection-label) { background: transparent; justify-content: flex-end; }
.row-content :deep(.n-base-selection-input) { text-align: right; padding-left: 0; }
.row-content :deep(.n-base-selection-input__content) { text-align: right; color: var(--admin-secondary); font-size: .9375rem; }
.row-content :deep(.n-base-selection-overlay) { justify-content: flex-end; text-align: right; padding-left: 0; }
.row-content :deep(.n-base-selection-overlay__wrapper) { margin-left: auto; }
.profile-security-action { display: flex; align-items: center; justify-content: space-between; width: 100%; min-height: 3rem; padding: .75rem 1rem; border-radius: 1.125rem; background: var(--admin-surface); color: var(--admin-accent); }
.profile-save-bar { position: sticky; bottom: 1rem; z-index: 5; display: flex; align-items: center; justify-content: space-between; gap: .75rem; flex-wrap: wrap; padding: .875rem 1rem; border: 1px solid var(--admin-border); border-radius: 1rem; background: var(--admin-chrome); backdrop-filter: blur(20px); box-shadow: none; }
.profile-group { border-radius: var(--admin-radius-card); }
.profile-save { padding: .5rem 1rem; background: var(--admin-primary-fill); color: white; border-radius: var(--admin-radius-action); font-weight: 600; }
.profile-save:disabled { opacity: .6; }
@media(max-width: 479px) { .profile-summary { padding-inline: 0; } .row-label { flex-basis: 5.75rem; } }
@media(prefers-reduced-transparency: reduce) { .profile-save-bar { background: var(--admin-surface); backdrop-filter: none; } }
</style>
