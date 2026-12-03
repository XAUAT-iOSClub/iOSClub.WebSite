<script setup lang="ts">
import AdminState from '@/components/admin/AdminState.vue'
import AdminSurface from '@/components/admin/AdminSurface.vue'
import { ref, onMounted, onBeforeUnmount } from 'vue';
import { useRouter } from 'vue-router';
import { useMessage } from 'naive-ui';
import Icon from '@/components/Icon.vue'
import draggable from 'vuedraggable';
import { CategoryService } from '../../services/CategoryService';
import type { CategoryModel } from '../../models';
import { useLayoutStore } from '../../stores/LayoutStore';

const message = useMessage();
const router = useRouter();
const layoutStore = useLayoutStore();
const loading = ref(true);
const loadFailed = ref(false);
const savingOrder = ref(false);
const categories = ref<CategoryModel[]>([]);

// 加载所有分类
const loadCategories = async () => {
  try {
    loading.value = true;
    loadFailed.value = false;
    categories.value = await CategoryService.getAllCategories();
  } catch (error) {
    loadFailed.value = true;
    message.error(error instanceof Error ? error.message : '加载分类失败');
  } finally {
    loading.value = false;
  }
};

// 跳转到单个分类设置页面
const goToCategorySetting = (category: CategoryModel) => {
  router.push(`/Centre/Category/${category.id}`);
};

// 拖拽开始事件
const onCategoryDragStart = () => {
  document.body.classList.add('dragging-active');
};

// 拖拽结束事件
const onCategoryDragEnd = async () => {
  savingOrder.value = true;
  try {
    const categoryOrders: Record<string, number> = {};
    categories.value.forEach((category, index) => {
      category.order = index;
      categoryOrders[category.id] = index;
    });

    await CategoryService.updateCategoryOrders(categoryOrders);
    message.success('顺序已更新');
  } catch (error) {
    message.error(error instanceof Error ? error.message : '更新失败');
    await loadCategories();
  } finally {
    savingOrder.value = false;
    document.body.classList.remove('dragging-active');
  }
};

const moveCategory = async (index: number, direction: number) => {
  if (savingOrder.value || loading.value) return;
  const target = index + direction;
  if (target < 0 || target >= categories.value.length) return;
  const item = categories.value.splice(index, 1)[0];
  if (!item) return;
  categories.value.splice(target, 0, item);
  await onCategoryDragEnd();
};

onMounted(() => {
  // 与 LayoutStore 交互
  layoutStore.setPageHeader(
      '文章分类',
      '管理内容结构与排序'
  );
  layoutStore.setShowPageActions(false);
  loadCategories();
});

onBeforeUnmount(() => {
  layoutStore.clearPageHeader();
  document.body.classList.remove('dragging-active');
});
</script>


<template>
  <div class="admin-page category-directory">
    <div class="directory-intro"><div><h2>内容目录</h2><p>拖动手柄或使用箭头调整分类顺序。</p></div><span role="status">{{ savingOrder ? '正在保存顺序…' : `${categories.length} 个分类` }}</span></div>
    <AdminSurface class="directory-surface">
      <AdminState v-if="loading" kind="loading" title="正在加载分类…" />
      <AdminState v-else-if="loadFailed" kind="error" title="无法读取分类"><button class="admin-retry" @click="loadCategories">重新加载</button></AdminState>
      <AdminState v-else-if="!categories.length" title="还没有分类" description="在文章编辑器中为文章设置分类后，可在这里管理目录顺序。" />
      <draggable v-else v-model="categories" item-key="id" handle=".drag-handle" ghost-class="drag-ghost" :disabled="savingOrder" @start="onCategoryDragStart" @end="onCategoryDragEnd">
        <template #item="{ element: category, index }">
          <div class="directory-row">
            <span class="drag-handle" aria-hidden="true"><Icon icon="grip-vertical" :size="17" /></span>
            <span class="directory-folder"><Icon icon="folder" :size="22" /></span>
            <button class="directory-name" @click="goToCategorySetting(category)">{{ category.name }}<span>顺序 {{ index + 1 }}</span></button>
            <div class="directory-controls">
              <button :disabled="savingOrder || index === 0" :aria-label="`上移 ${category.name}`" @click="moveCategory(index, -1)"><Icon icon="arrow-up" :size="16" /></button>
              <button :disabled="savingOrder || index === categories.length - 1" :aria-label="`下移 ${category.name}`" @click="moveCategory(index, 1)"><Icon icon="arrow-down" :size="16" /></button>
              <button :aria-label="`设置 ${category.name}`" @click="goToCategorySetting(category)"><Icon icon="chevron-right" :size="17" /></button>
            </div>
          </div>
        </template>
      </draggable>
    </AdminSurface>
  </div>
</template>

<style scoped>
.category-directory { max-width: 68rem !important; }
.directory-intro { display: flex; justify-content: space-between; align-items: center; gap: 1rem; flex-wrap: wrap; margin: 0 0 1.25rem; }
.directory-intro h2 { font-size: 1.0625rem; font-weight: 600; }
.directory-intro p, .directory-intro > span { font-size: .8125rem; color: var(--admin-secondary); margin-top: .375rem; }
.directory-surface { overflow: hidden; }
.directory-row { display: flex; align-items: center; gap: 1rem; padding: 1rem 1.25rem; border-bottom: 1px solid var(--admin-border); }
.directory-row:last-child { border-bottom: 0; }
.drag-handle { color: var(--admin-secondary); cursor: grab; touch-action: none; padding-block: .5rem; }
.directory-folder { display: grid; place-items: center; width: 2.5rem; height: 2.5rem; border-radius: .625rem; background: var(--admin-selection); color: var(--admin-accent); }
.directory-name { flex: 1; min-width: 0; text-align: left; font-size: .9375rem; font-weight: 600; overflow-wrap: anywhere; }
.directory-name span { display: block; margin-top: .25rem; font-weight: 400; font-size: .75rem; color: var(--admin-secondary); }
.directory-controls { display: flex; gap: .25rem; }
.directory-controls button { display: grid; place-items: center; min-width: 2.25rem; min-height: 2.25rem; border-radius: .5rem; color: var(--admin-secondary); }
.directory-controls button:hover { background: var(--admin-raised); }
.directory-controls button:disabled { opacity: .3; cursor: not-allowed; }
.drag-ghost { opacity: .35; background: var(--admin-selection); }
@media (max-width: 479px) { .directory-row { gap: .625rem; padding: .875rem; flex-wrap: wrap; } .directory-folder { display: none; } }
@media (pointer: coarse) { .directory-controls button { min-width: 2.75rem; min-height: 2.75rem; } }
</style>
