<template>
  <section class="page" :data-module="meta.key">
    <header class="page-head">
      <div>
        <h2>{{ meta.name }}</h2>
        <p class="page-desc">{{ meta.desc }}</p>
      </div>
      <div class="page-actions">
        <label class="operator-box">
          <span>当前操作人</span>
          <input v-model="operator" data-testid="operator" placeholder="例如 林岚" />
        </label>
        <button class="btn primary" data-testid="open-create" type="button" @click="openCreate">
          登记{{ meta.entity }}
        </button>
        <button class="btn" data-testid="export" type="button" @click="exportRows">
          导出{{ meta.name }}清单
        </button>
      </div>
    </header>

    <div class="stat-row">
      <article v-for="item in stats" :key="item.label" class="stat-card">
        <span class="stat-label">{{ item.label }}</span>
        <strong class="stat-value">{{ item.value }}</strong>
      </article>
    </div>

    <p class="status-legend">
      <span v-for="item in statusSummary" :key="item.status" class="legend-item">
        {{ item.status }}：{{ item.count }}
      </span>
    </p>

    <form class="filter-bar" @submit.prevent="reload">
      <label v-for="field in filterFields" :key="field" class="filter-item">
        <span>{{ field }}</span>
        <input v-model="filters[field]" :data-testid="`filter-${field}`" :placeholder="`按${field}检索`" />
      </label>
      <button class="btn" data-testid="query" type="submit">查询</button>
      <button class="btn ghost" data-testid="reset" type="button" @click="resetFilters">重置条件</button>
    </form>

    <div class="table-scroll"><table class="data-table">
      <thead>
        <tr>
          <th v-for="column in meta.fields" :key="column">{{ column }}</th>
          <th>当前状态</th>
          <th>版本</th>
          <th>可执行动作</th>
        </tr>
      </thead>
      <tbody>
        <template v-for="row in rows" :key="String(row.id)">
          <tr :data-testid="`row-${row.id}`" :data-status="String(row.status)">
            <td v-for="column in meta.fields" :key="column">{{ row[column] ?? '—' }}</td>
            <td>{{ row.status }}</td>
            <td>第 {{ row.version }} 版</td>
            <td class="row-actions">
              <button
                v-for="action in meta.actions"
                :key="action"
                class="link"
                type="button"
                :data-testid="`action-${row.id}-${action}`"
                @click="openAction(action, row)"
              >
                {{ action }}
              </button>
              <button class="link" type="button" :data-testid="`detail-${row.id}`" @click="toggleDetail(row)">
                {{ expandedId === row.id ? '收起' : '关联与回执' }}
              </button>
            </td>
          </tr>
          <tr v-if="expandedId === row.id" class="detail-row">
            <td :colspan="meta.fields.length + 3">
              <div class="detail-box">
                <p class="detail-line">
                  <span v-for="field in meta.detailFields" :key="field" class="detail-chip">
                    {{ field }}：{{ row[field] ?? '—' }}
                  </span>
                </p>
                <p v-if="detailError" class="error-text">{{ detailError }}</p>
                <div class="detail-columns">
                  <div>
                    <h4>关联单据</h4>
                    <ul v-if="related.length" class="related-list">
                      <li v-for="item in related" :key="`${item.module}-${item.id}`">
                        <RouterLink :to="`/${item.module}`">{{ item.label }}</RouterLink>
                        <span>{{ item.status }}</span>
                        <em>{{ item.summary }}</em>
                      </li>
                    </ul>
                    <p v-else class="empty-state">这张单据还没有关联到其他模块的记录</p>
                  </div>
                  <div>
                    <h4>操作回执</h4>
                    <ul v-if="receipts.length" class="receipt-list">
                      <li v-for="item in receipts" :key="item.key">
                        <span>{{ item.action }}</span>
                        <span>{{ item.operator || '未署名' }}</span>
                        <em>{{ item.created_at }}</em>
                      </li>
                    </ul>
                    <p v-else class="empty-state">这张单据还没有带请求号的动作回执</p>
                  </div>
                </div>
              </div>
            </td>
          </tr>
        </template>
        <tr v-if="!rows.length">
          <td :colspan="meta.fields.length + 3" class="empty-state">
            暂无{{ meta.name }}数据，可先登记{{ meta.entity }}
          </td>
        </tr>
      </tbody>
    </table></div>

    <div v-if="showCreate" class="modal-backdrop" data-testid="create-modal">
      <form class="modal" @submit.prevent="submitCreate">
        <h3>登记{{ meta.entity }}</h3>
        <label v-for="field in meta.fields" :key="field" class="create-field">
          <span>{{ field }}</span>
          <input v-model="createValues[field]" :data-testid="`create-${field}`" :required="meta.fields.slice(0, 3).includes(field)" />
        </label>
        <div class="page-actions">
          <button class="btn" type="button" @click="showCreate = false">取消</button>
          <button class="btn primary" data-testid="submit-create" type="submit" :disabled="creating">
            {{ creating ? '提交中…' : '确认登记' }}
          </button>
        </div>
      </form>
    </div>

    <div v-if="pendingAction" class="modal-backdrop" data-testid="action-modal">
      <form class="modal" @submit.prevent="submitAction">
        <h3>{{ pendingAction.action }}：{{ meta.entity }} {{ pendingAction.row.id }}</h3>
        <p class="page-desc">
          提交时带上第 {{ pendingAction.row.version }} 版；服务端发现版本已经变化会拒绝本次提交。
        </p>
        <label v-for="field in actionFields" :key="field" class="create-field">
          <span>{{ field }}</span>
          <input v-model="actionValues[field]" :data-testid="`action-value-${field}`" />
        </label>
        <div class="page-actions">
          <button class="btn" type="button" @click="pendingAction = null">取消</button>
          <button class="btn primary" data-testid="submit-action" type="submit" :disabled="acting">
            {{ acting ? '提交中…' : '确认提交' }}
          </button>
        </div>
      </form>
    </div>

    <footer class="page-foot">
      <span>共 {{ total }} 条{{ meta.name }}记录</span>
      <span v-if="errorMessage" class="error-text" data-testid="error">{{ errorMessage }}</span>
    </footer>
  </section>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'

import {
  createEntry,
  downloadEntries,
  listEntries,
  loadReceipts,
  loadRelated,
  moduleMeta,
  newRequestKey,
  runAction as applyAction,
} from '@/api/backend-service'
import type { EntryRow, ReceiptRow, RelatedRow } from '@/data/types'

// 不同动作需要技术员当场补录的字段；没列出的动作直接提交。
const ACTION_VALUE_FIELDS: Record<string, string[]> = {
  完成播种: ['实际粒数'],
  完成灌溉: ['实际用水量'],
  跳过灌溉: ['跳过原因'],
  提交巡检: ['问题类别', '发现问题'],
  提交诊断: ['发病面积'],
  开始处置: ['处置方案'],
  统计成活: ['成活率'],
  完成移栽: ['实际移栽数量'],
  结束炼苗: ['通风强度'],
  中止炼苗: ['中止原因'],
  登记结果: ['检测结果'],
  提交分级: ['合格数量'],
  退回分级: ['退回原因'],
  修订规格: ['每箱数量'],
  登记拒收: ['拒收原因'],
  摆放穴盘: ['所在苗床'],
  撤回施肥: ['撤回原因'],
  丢弃读数: ['丢弃原因'],
}

const props = defineProps<{ moduleKey: string }>()
const meta = moduleMeta(props.moduleKey)
const rows = ref<EntryRow[]>([])
const total = ref(0)
const errorMessage = ref('')
const detailError = ref('')
const filters = ref<Record<string, string>>({})
const filterFields = meta.fields.slice(0, 3)
const showCreate = ref(false)
const creating = ref(false)
const createValues = ref<Record<string, string>>({})
const operator = ref('')
const expandedId = ref<number | null>(null)
const related = ref<RelatedRow[]>([])
const receipts = ref<ReceiptRow[]>([])
const pendingAction = ref<{ action: string; row: EntryRow } | null>(null)
const actionValues = ref<Record<string, string>>({})
const acting = ref(false)

const stats = computed(() => [
  { label: meta.metrics[0], value: total.value },
  { label: meta.metrics[1], value: rows.value.filter((row) => row.status === meta.statuses[1]).length },
  {
    label: meta.metrics[2],
    value: rows.value.filter((row) => row.status === (meta.statuses.includes('已确认') ? '已确认' : meta.statuses[meta.statuses.length - 1])).length,
  },
])
const statusSummary = computed(() =>
  meta.statuses.map((status) => ({
    status,
    count: rows.value.filter((row) => String(row.status) === status).length,
  })),
)
const actionFields = computed(() =>
  pendingAction.value ? ACTION_VALUE_FIELDS[pendingAction.value.action] ?? [] : [],
)

function resetFilters() {
  filters.value = {}
  void reload()
}

async function exportRows() {
  errorMessage.value = ''
  try {
    await downloadEntries(meta.key, filters.value)
  } catch (error) {
    errorMessage.value = error instanceof Error ? error.message : '导出失败'
  }
}

function openCreate() {
  createValues.value = Object.fromEntries(meta.fields.map((field) => [field, '']))
  errorMessage.value = ''
  showCreate.value = true
}

async function submitCreate() {
  creating.value = true
  errorMessage.value = ''
  try {
    const result = await createEntry(
      meta.key, createValues.value, operator.value, newRequestKey(`${meta.key}-new`))
    if (!result.ok) throw new Error(result.message)
    showCreate.value = false
    await reload()
  } catch (error) {
    errorMessage.value = error instanceof Error ? error.message : '登记失败'
  } finally {
    creating.value = false
  }
}

function openAction(action: string, row: EntryRow) {
  errorMessage.value = ''
  actionValues.value = Object.fromEntries(
    (ACTION_VALUE_FIELDS[action] ?? []).map((field) => [field, String(row[field] ?? '')]),
  )
  pendingAction.value = { action, row }
}

async function submitAction() {
  if (!pendingAction.value) return
  const { action, row } = pendingAction.value
  acting.value = true
  errorMessage.value = ''
  try {
    const result = await applyAction(meta.key, Number(row.id), action, {
      operator: operator.value,
      expectedVersion: Number(row.version),
      requestKey: newRequestKey(`${meta.key}-${row.id}-${action}`),
      values: actionValues.value,
    })
    if (!result.ok) throw new Error(result.message)
    pendingAction.value = null
    await reload()
    if (expandedId.value === Number(row.id)) await loadDetail(row)
  } catch (error) {
    errorMessage.value = error instanceof Error ? error.message : '操作失败'
  } finally {
    acting.value = false
  }
}

async function loadDetail(row: EntryRow) {
  detailError.value = ''
  try {
    related.value = await loadRelated(meta.key, Number(row.id))
    receipts.value = await loadReceipts(meta.key, Number(row.id))
  } catch (error) {
    detailError.value = error instanceof Error ? error.message : '关联单据读取失败'
  }
}

async function toggleDetail(row: EntryRow) {
  const id = Number(row.id)
  if (expandedId.value === id) {
    expandedId.value = null
    return
  }
  expandedId.value = id
  await loadDetail(row)
}

let requestNumber = 0
async function reload() {
  const current = ++requestNumber
  errorMessage.value = ''
  try {
    const payload = await listEntries(meta.key, filters.value)
    if (current !== requestNumber) return
    rows.value = payload.items
    total.value = payload.total
  } catch (error) {
    if (current === requestNumber) errorMessage.value = error instanceof Error ? error.message : '业务列表读取失败'
  }
}

onMounted(reload)
</script>
