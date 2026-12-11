<template>
  <div class="page-container">
    <!-- 搜索栏 -->
    <div class="search-bar">
      <el-input
        v-model="searchForm.keyword"
        placeholder="搜索用户名/手机号/邮箱"
        prefix-icon="Search"
        clearable
        style="width: 260px"
        @clear="loadUsers"
        @keyup.enter="loadUsers"
      />
      <el-select v-model="searchForm.status" placeholder="状态筛选" clearable style="width: 120px" @change="loadUsers">
        <el-option label="正常" :value="1" />
        <el-option label="禁用" :value="0" />
      </el-select>
      <el-button type="primary" @click="loadUsers">
        <el-icon><Search /></el-icon>查询
      </el-button>
      <el-button @click="resetSearch">
        <el-icon><Refresh /></el-icon>重置
      </el-button>
    </div>

    <!-- 操作栏 -->
    <div class="page-header">
      <span class="page-title">用户列表</span>
      <el-button type="primary" @click="handleAdd">
        <el-icon><Plus /></el-icon>新增用户
      </el-button>
    </div>

    <!-- 用户表格 -->
    <el-table :data="users" style="width: 100%" v-loading="loading" border stripe row-key="id">
      <el-table-column prop="id" label="ID" width="70" align="center">
        <template #default="{ row }">
          {{ row.id?.substring(0, 8) }}...
        </template>
      </el-table-column>
      <el-table-column prop="username" label="用户名" width="120" />
      <el-table-column prop="nickname" label="昵称" width="120" />
      <el-table-column prop="mobile" label="手机号" width="140" />
      <el-table-column prop="email" label="邮箱" min-width="180" show-overflow-tooltip />
      <el-table-column prop="balance" label="余额" width="110" align="right">
        <template #default="{ row }">
          ¥{{ Number(row.balance || 0).toFixed(2) }}
        </template>
      </el-table-column>
      <el-table-column prop="is_active" label="状态" width="100" align="center">
        <template #default="{ row }">
          <el-switch
            v-model="row.is_active"
            :active-value="true"
            :inactive-value="false"
            @change="handleStatusChange(row)"
          />
        </template>
      </el-table-column>
      <el-table-column prop="date_joined" label="注册时间" width="180" />
      <el-table-column label="操作" width="180" align="center" fixed="right">
        <template #default="{ row }">
          <el-button text type="primary" size="small" @click="handleEdit(row)">编辑</el-button>
          <el-button text type="danger" size="small" @click="handleDelete(row)">删除</el-button>
        </template>
      </el-table-column>
      <template #empty>
        <el-empty description="暂无用户数据" :image-size="80" />
      </template>
    </el-table>

    <!-- 分页 -->
    <div style="margin-top: 16px; display: flex; justify-content: flex-end">
      <el-pagination
        v-model:current-page="currentPage"
        v-model:page-size="pageSize"
        :total="total"
        :page-sizes="[10, 20, 50]"
        layout="total, sizes, prev, pager, next, jumper"
        @size-change="loadUsers"
        @current-change="loadUsers"
      />
    </div>

    <!-- 新增/编辑弹窗 -->
    <el-dialog v-model="showDialog" :title="isEdit ? '编辑用户' : '新增用户'" width="520px" destroy-on-close>
      <el-form ref="formRef" :model="form" :rules="rules" label-width="80px">
        <el-alert
          v-if="!isEdit"
          type="info"
          :closable="false"
          show-icon
          title="创建接口暂不支持设置初始密码，用户创建后需在服务端重置密码"
          style="margin-bottom: 16px"
        />
        <el-form-item label="用户名" prop="username">
          <el-input v-model="form.username" placeholder="请输入用户名" :disabled="isEdit" />
        </el-form-item>
        <el-form-item label="昵称" prop="nickname">
          <el-input v-model="form.nickname" placeholder="请输入昵称" />
        </el-form-item>
        <el-form-item label="手机号" prop="mobile">
          <el-input v-model="form.mobile" placeholder="请输入手机号" />
        </el-form-item>
        <el-form-item label="邮箱" prop="email">
          <el-input v-model="form.email" placeholder="请输入邮箱" />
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
import { ref, reactive, onMounted } from 'vue'
import { ElMessageBox, ElMessage, type FormInstance, type FormRules } from 'element-plus'
import { getUsers, createUser, patchUser, deleteUser } from '@/api/system'
import { isHandledError } from '@/api/request'

const users = ref<any[]>([])
const loading = ref(false)
const currentPage = ref(1)
const pageSize = ref(10)
const total = ref(0)
const showDialog = ref(false)
const isEdit = ref(false)
const editId = ref<string | null>(null)
const submitting = ref(false)

const searchForm = reactive({
  keyword: '',
  status: undefined as number | undefined
})

const formRef = ref<FormInstance>()
const form = reactive({
  username: '',
  nickname: '',
  mobile: '',
  email: ''
})

const rules: FormRules = {
  username: [{ required: true, message: '请输入用户名', trigger: 'blur' }],
  nickname: [{ required: true, message: '请输入昵称', trigger: 'blur' }]
}

/** 加载用户列表 */
async function loadUsers() {
  loading.value = true
  try {
    const res = await getUsers({
      page: currentPage.value,
      limit: pageSize.value,
      search: searchForm.keyword || undefined,
      is_active: searchForm.status
    }) as any
    // 处理响应数据格式：{code, msg, data: {page, total, limit, data: [...]}}
    const data = res?.data || res
    const items = data?.data || data?.items || data?.results || (Array.isArray(data) ? data : [])
    users.value = items
    total.value = data?.total || items.length || 0
  } catch (err) {
    console.error('加载用户列表失败:', err)
    if (!isHandledError(err)) ElMessage.error('加载用户列表失败')
  } finally {
    loading.value = false
  }
}

/** 重置搜索 */
function resetSearch() {
  searchForm.keyword = ''
  searchForm.status = undefined
  currentPage.value = 1
  loadUsers()
}

/** 新增用户 */
function handleAdd() {
  isEdit.value = false
  editId.value = null
  Object.assign(form, { username: '', nickname: '', mobile: '', email: '' })
  showDialog.value = true
}

/** 编辑用户 */
function handleEdit(user: any) {
  isEdit.value = true
  editId.value = user.id
  Object.assign(form, {
    username: user.username,
    nickname: user.nickname || '',
    mobile: user.mobile || '',
    email: user.email || ''
  })
  showDialog.value = true
}

/** 提交表单 */
async function handleSubmit() {
  const valid = await formRef.value?.validate().catch(() => false)
  if (!valid) return

  submitting.value = true
  try {
    if (isEdit.value && editId.value) {
      // PATCH：部分更新，避免 PUT 触发 username 必填校验
      await patchUser(editId.value, { ...form })
      ElMessage.success('更新成功')
    } else {
      await createUser(form)
      ElMessage.success('创建成功')
    }
    showDialog.value = false
    loadUsers()
  } catch {
    // 错误已在拦截器中处理
  } finally {
    submitting.value = false
  }
}

/** 状态变更 */
async function handleStatusChange(user: any) {
  try {
    // PATCH：UserCreateUpdateSerializer 的 username 为必填，PUT 只传 is_active 会 400
    await patchUser(user.id, { is_active: user.is_active })
    ElMessage.success('状态更新成功')
  } catch {
    // 回滚状态
    user.is_active = !user.is_active
  }
}

/** 删除用户 */
async function handleDelete(user: any) {
  try {
    await ElMessageBox.confirm('确定删除该用户？删除后不可恢复', '确认删除', { type: 'warning' })
    await deleteUser(user.id)
    ElMessage.success('删除成功')
    loadUsers()
  } catch {
    // 用户取消
  }
}

onMounted(() => {
  loadUsers()
})
</script>
