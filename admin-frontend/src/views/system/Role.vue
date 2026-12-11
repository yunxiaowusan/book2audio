<template>
  <div class="page-container">
    <!-- 操作栏 -->
    <div class="page-header">
      <span class="page-title">角色管理</span>
      <el-button type="primary" @click="handleAdd">
        <el-icon><Plus /></el-icon>新增角色
      </el-button>
    </div>

    <!-- 角色表格 -->
    <el-table :data="roles" style="width: 100%" v-loading="loading" border stripe>
      <el-table-column prop="id" label="ID" width="70" align="center" />
      <el-table-column prop="name" label="角色名称" width="150" />
      <el-table-column prop="key" label="角色标识" width="150" />
      <el-table-column prop="remark" label="描述" min-width="200" show-overflow-tooltip />
      <el-table-column prop="menu_count" label="菜单权限" min-width="250">
        <template #default="{ row }">
          <el-tag v-if="row.menu_count" size="small" type="success">
            {{ row.menu_count }} 个菜单
          </el-tag>
          <span v-else style="color: var(--text-secondary); font-size: 12px">未分配</span>
        </template>
      </el-table-column>
      <el-table-column prop="status" label="状态" width="80" align="center">
        <template #default="{ row }">
          <el-tag :type="row.status === 1 ? 'success' : 'danger'" size="small">
            {{ row.status === 1 ? '正常' : '禁用' }}
          </el-tag>
        </template>
      </el-table-column>
      <el-table-column prop="create_datetime" label="创建时间" width="180" />
      <el-table-column label="操作" width="150" align="center" fixed="right">
        <template #default="{ row }">
          <el-button text type="primary" size="small" @click="handleEdit(row)">编辑</el-button>
          <el-button text type="danger" size="small" @click="handleDelete(row)">删除</el-button>
        </template>
      </el-table-column>
      <template #empty>
        <el-empty description="暂无角色数据" :image-size="80" />
      </template>
    </el-table>

    <!-- 分页 -->
    <div style="margin-top: 16px; display: flex; justify-content: flex-end">
      <el-pagination
        v-model:current-page="currentPage"
        v-model:page-size="pageSize"
        :total="total"
        :page-sizes="[10, 20, 50]"
        layout="total, sizes, prev, pager, next"
        @size-change="loadRoles"
        @current-change="loadRoles"
      />
    </div>

    <!-- 新增/编辑弹窗 -->
    <el-dialog v-model="showDialog" :title="isEdit ? '编辑角色' : '新增角色'" width="600px" destroy-on-close>
      <el-form ref="formRef" :model="form" :rules="rules" label-width="80px">
        <el-form-item label="角色名称" prop="name">
          <el-input v-model="form.name" placeholder="请输入角色名称" />
        </el-form-item>
        <el-form-item label="角色标识" prop="key">
          <el-input v-model="form.key" placeholder="如 admin, editor" />
        </el-form-item>
        <el-form-item label="描述">
          <el-input v-model="form.remark" type="textarea" :rows="3" placeholder="请输入角色描述" />
        </el-form-item>
        <el-form-item label="权限分配">
          <div v-loading="treeLoading" style="width: 100%">
            <el-tree
              ref="treeRef"
              :data="permissionTree"
              :props="{ label: 'name', children: 'children' }"
              show-checkbox
              node-key="id"
              style="width: 100%"
            />
            <el-alert
              v-if="!menuIdsLoaded"
              type="warning"
              :closable="false"
              show-icon
              title="暂无该角色的权限数据，请稍后重试"
              style="margin-top: 8px"
            />
          </div>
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
import { ref, reactive, onMounted, nextTick } from 'vue'
import { ElMessageBox, ElMessage, type FormInstance, type FormRules } from 'element-plus'
import { getRoles, createRole, updateRole, deleteRole, getMenuTree, getRoleMenuIds } from '@/api/system'
import { isHandledError } from '@/api/request'

const roles = ref<any[]>([])
const loading = ref(false)
const currentPage = ref(1)
const pageSize = ref(10)
const total = ref(0)
const showDialog = ref(false)
const isEdit = ref(false)
const editId = ref<string | null>(null)
const submitting = ref(false)
const treeRef = ref()

const formRef = ref<FormInstance>()
const form = reactive({
  name: '',
  key: '',
  remark: '',
  // 菜单 id 为 32 位 uuid 字符串，必须与 el-tree 的 node-key 保持一致
  menu_ids: [] as string[]
})

const rules: FormRules = {
  name: [{ required: true, message: '请输入角色名称', trigger: 'blur' }],
  key: [{ required: true, message: '请输入角色标识', trigger: 'blur' }]
}

/** 权限树结构（后端 /system/menu_tree/ 已递归返回 children） */
const permissionTree = ref<any[]>([])
const treeLoading = ref(false)
/** 是否已成功取到该角色的权限数据 */
const menuIdsLoaded = ref(true)

/**
 * 加载菜单树
 *
 * 用后端专用的 menu_tree 接口：它返回的是未分页的递归树，
 * 而 /system/menu/ 列表接口默认每页 10 条且自带递归 children，不适合做权限树。
 */
async function loadMenuTree() {
  treeLoading.value = true
  try {
    const res = await getMenuTree() as any
    const data = res?.data || res
    const tree = Array.isArray(data) ? data : (data?.items || data?.data || [])
    permissionTree.value = tree
  } catch {
    permissionTree.value = []
  } finally {
    treeLoading.value = false
  }
}

/** 加载角色列表 */
async function loadRoles() {
  loading.value = true
  try {
    // 后端分页参数为 limit（默认 10）
    const res = await getRoles({ page: currentPage.value, limit: pageSize.value }) as any
    const data = res?.data || res
    roles.value = data?.items || data?.data || data?.results || (Array.isArray(data) ? data : [])
    total.value = data?.total || (Array.isArray(data) ? data.length : 0)
  } catch (err) {
    console.error('加载角色列表失败:', err)
    if (!isHandledError(err)) ElMessage.error('加载角色列表失败')
  } finally {
    loading.value = false
  }
}

/** 新增角色 */
async function handleAdd() {
  isEdit.value = false
  editId.value = null
  Object.assign(form, { name: '', key: '', remark: '', menu_ids: [] })
  menuIdsLoaded.value = true
  await loadMenuTree()
  showDialog.value = true
  await nextTick()
  treeRef.value?.setCheckedKeys([])
}

/** 编辑角色 */
async function handleEdit(role: any) {
  isEdit.value = true
  editId.value = role.id
  Object.assign(form, {
    name: role.name,
    key: role.key || '',
    remark: role.remark || '',
    menu_ids: []
  })
  menuIdsLoaded.value = false
  await loadMenuTree()
  showDialog.value = true
  await nextTick()

  // 角色列表已带 menu_ids（字符串数组）；拿不到时再用 role_data 接口兜底
  let loaded = Array.isArray(role.menu_ids)
  let ids: string[] = loaded ? role.menu_ids.map((id: any) => String(id)) : []
  if (!loaded) {
    try {
      const res = await getRoleMenuIds(role.id) as any
      const data = res?.data || res
      ids = Array.isArray(data?.menu_ids) ? data.menu_ids.map((id: any) => String(id)) : []
      loaded = true
    } catch (err) {
      console.error('加载角色权限失败:', err)
      if (!isHandledError(err)) ElMessage.error('加载角色权限失败')
    }
  }
  form.menu_ids = ids
  menuIdsLoaded.value = loaded
  await nextTick()
  treeRef.value?.setCheckedKeys(ids)
}

/** 提交表单 */
async function handleSubmit() {
  const valid = await formRef.value?.validate().catch(() => false)
  if (!valid) return

  // 获取选中的权限
  const checkedKeys = treeRef.value?.getCheckedKeys(false) || []
  const halfCheckedKeys = treeRef.value?.getHalfCheckedKeys() || []
  form.menu_ids = [...checkedKeys, ...halfCheckedKeys]

  submitting.value = true
  try {
    if (isEdit.value && editId.value) {
      await updateRole(editId.value, form)
      ElMessage.success('更新成功')
    } else {
      // 后端 RoleSerializer 对多对多 menu 未实现 create()：
      // 只要请求里带 menu_ids（即使是空数组），Django 都会拒绝直接赋值给多对多字段。
      // 这里先不带权限建角色，再用 update 补权限（update 走 .set()，可以正常写入）。
      const created = await createRole({
        name: form.name,
        key: form.key,
        remark: form.remark
      }) as any
      const newId = created?.data?.id ?? created?.id
      if (newId && form.menu_ids.length > 0) {
        await updateRole(newId, { ...form })
      }
      ElMessage.success('创建成功')
    }
    showDialog.value = false
    loadRoles()
  } catch {
    // 错误已在拦截器中处理
  } finally {
    submitting.value = false
  }
}

/** 删除角色 */
async function handleDelete(role: any) {
  try {
    await ElMessageBox.confirm('确定删除该角色？', '确认删除', { type: 'warning' })
    await deleteRole(role.id)
    ElMessage.success('删除成功')
    loadRoles()
  } catch {
    // 用户取消
  }
}

onMounted(() => {
  loadRoles()
  loadMenuTree()
})
</script>
