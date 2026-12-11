<template>
  <div class="page-container">
    <!-- 操作栏 -->
    <div class="page-header">
      <span class="page-title">菜单管理</span>
      <el-button type="primary" @click="handleAdd()">
        <el-icon><Plus /></el-icon>新增菜单
      </el-button>
    </div>

    <!-- 菜单树形表格 -->
    <el-table
      :data="menus"
      style="width: 100%"
      row-key="id"
      :tree-props="{ children: 'children' }"
      v-loading="loading"
      border
    >
      <el-table-column prop="name" label="菜单名称" min-width="180" />
      <el-table-column prop="web_path" label="路由路径" width="200" />
      <el-table-column prop="icon" label="图标" width="100" align="center">
        <template #default="{ row }">
          <el-icon v-if="row.icon"><component :is="row.icon" /></el-icon>
        </template>
      </el-table-column>
      <el-table-column prop="sort" label="排序" width="80" align="center" />
      <el-table-column prop="visible" label="是否可见" width="100" align="center">
        <template #default="{ row }">
          <el-tag :type="row.visible ? 'success' : 'info'" size="small">
            {{ row.visible ? '可见' : '隐藏' }}
          </el-tag>
        </template>
      </el-table-column>
      <el-table-column prop="create_datetime" label="创建时间" width="180" />
      <el-table-column label="操作" width="220" align="center" fixed="right">
        <template #default="{ row }">
          <el-button text type="primary" size="small" @click="handleEdit(row)">编辑</el-button>
          <el-button text type="primary" size="small" @click="handleAdd(row)">添加子菜单</el-button>
          <el-button text type="danger" size="small" @click="handleDelete(row)">删除</el-button>
        </template>
      </el-table-column>
      <template #empty>
        <el-empty description="暂无菜单数据" :image-size="80" />
      </template>
    </el-table>

    <!-- 新增/编辑弹窗 -->
    <el-dialog v-model="showDialog" :title="isEdit ? '编辑菜单' : '新增菜单'" width="520px" destroy-on-close>
      <el-form ref="formRef" :model="form" :rules="rules" label-width="100px">
        <el-form-item label="上级菜单">
          <el-tree-select
            v-model="form.parent"
            :data="menuTreeOptions"
            :props="{ label: 'name', value: 'id', children: 'children' }"
            node-key="id"
            placeholder="无则为顶级菜单"
            clearable
            check-strictly
            style="width: 100%"
          />
        </el-form-item>
        <el-form-item label="菜单名称" prop="name">
          <el-input v-model="form.name" placeholder="请输入菜单名称" />
        </el-form-item>
        <el-form-item label="路由路径" prop="web_path">
          <el-input v-model="form.web_path" placeholder="请输入路由路径，如 /system/user" />
        </el-form-item>
        <el-form-item label="图标">
          <el-input v-model="form.icon" placeholder="请输入 Element Plus 图标名称" />
        </el-form-item>
        <el-form-item label="排序">
          <el-input-number v-model="form.sort" :min="0" :max="999" />
        </el-form-item>
        <el-form-item label="是否可见">
          <el-switch v-model="form.visible" />
        </el-form-item>
      </el-form>
      <template #footer>
        <div class="dialog-footer">
          <el-button @click="showDialog = false">取消</el-button>
          <el-button type="primary" :loading="submitting" @click="handleSubmit">确定</el-button>
        </div>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { ref, reactive, computed, onMounted } from 'vue'
import { ElMessageBox, ElMessage, type FormInstance, type FormRules } from 'element-plus'
import { getMenus, createMenu, updateMenu, deleteMenu } from '@/api/system'
import { isHandledError } from '@/api/request'

const menus = ref<any[]>([])
const loading = ref(false)
const showDialog = ref(false)
const isEdit = ref(false)
// 菜单 id 为 32 位 uuid 字符串
const editId = ref<string | null>(null)
const submitting = ref(false)

const formRef = ref<FormInstance>()
const form = reactive({
  // 顶级菜单为 null；后端 Menu.parent 是可空 FK，传 0 会触发完整性错误
  parent: null as number | string | null,
  name: '',
  web_path: '',
  icon: '',
  sort: 0,
  visible: true
})

const rules: FormRules = {
  name: [{ required: true, message: '请输入菜单名称', trigger: 'blur' }],
  web_path: [{ required: true, message: '请输入路由路径', trigger: 'blur' }]
}

/** 将扁平列表转换为树形结构 */
function buildTree(items: any[], parentId: string | null = null): any[] {
  return items
    .filter(item => item.parent === parentId || (parentId === null && !items.some(i => i.id === item.parent)))
    .map(item => ({
      ...item,
      children: buildTree(items, item.id)
    }))
    .sort((a, b) => (a.sort || 0) - (b.sort || 0))
}

/** 菜单树选择器数据 */
const menuTreeOptions = computed(() => {
  return [{ id: 0, name: '顶级菜单', children: menus.value }]
})

/** 加载菜单列表 */
async function loadMenus() {
  loading.value = true
  try {
    // 后端分页参数为 limit，默认只有 10 条；菜单需要全量才能构树
    const res = await getMenus({ limit: 999 }) as any
    const data = res?.data || res
    const flatList = Array.isArray(data) ? data : (data?.items || data?.data || data?.results || [])
    // 后端 MenuSerializer 已带递归 children，此处按 parent 重建扁平树，避免重复渲染
    menus.value = buildTree(flatList)
  } catch (err) {
    console.error('加载菜单列表失败:', err)
    if (!isHandledError(err)) ElMessage.error('加载菜单列表失败')
  } finally {
    loading.value = false
  }
}

/** 新增菜单 */
function handleAdd(parent?: any) {
  isEdit.value = false
  editId.value = null
  Object.assign(form, {
    parent: parent ? parent.id : null,
    name: '',
    web_path: '',
    icon: '',
    sort: 0,
    visible: true
  })
  showDialog.value = true
}

/** 编辑菜单 */
function handleEdit(menu: any) {
  isEdit.value = true
  editId.value = menu.id
  Object.assign(form, {
    parent: menu.parent ?? null,
    name: menu.name,
    web_path: menu.web_path,
    icon: menu.icon || '',
    sort: menu.sort || 0,
    visible: menu.visible !== false
  })
  showDialog.value = true
}

/** 提交表单 */
async function handleSubmit() {
  const valid = await formRef.value?.validate().catch(() => false)
  if (!valid) return

  submitting.value = true
  try {
    // 顶级菜单必须传 null，不能传 0（后端 Menu.parent 是可空 FK）
    const payload = {
      ...form,
      parent: form.parent === 0 || form.parent === undefined ? null : form.parent
    }
    if (isEdit.value && editId.value) {
      await updateMenu(editId.value, payload)
      ElMessage.success('更新成功')
    } else {
      await createMenu(payload)
      ElMessage.success('创建成功')
    }
    showDialog.value = false
    loadMenus()
  } catch {
    // 错误已在拦截器中处理
  } finally {
    submitting.value = false
  }
}

/** 删除菜单 */
async function handleDelete(menu: any) {
  try {
    await ElMessageBox.confirm('确定删除该菜单？子菜单也会被删除', '确认删除', { type: 'warning' })
    await deleteMenu(menu.id)
    ElMessage.success('删除成功')
    loadMenus()
  } catch {
    // 用户取消
  }
}

onMounted(() => {
  loadMenus()
})
</script>
