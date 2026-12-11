/**
 * ECharts 按需引入（tree-shaking）
 *
 * 之前三个图表页（monitor/System.vue、finance/Statistics.vue、Dashboard.vue）都是
 * `import * as echarts from 'echarts'`，会把整个 ECharts（≈1 MB）打进一个 chunk。
 * 这里只注册项目实际用到的图表与组件，页面统一从本模块 import。
 *
 * 新增图表/组件时，记得在下面的 use() 里补上对应模块，否则运行时会报「Component not found」。
 */
import * as echarts from 'echarts/core'
import { LineChart, PieChart, GaugeChart } from 'echarts/charts'
import { TooltipComponent, LegendComponent, GridComponent } from 'echarts/components'
import { CanvasRenderer } from 'echarts/renderers'
import type { ComposeOption, ECharts } from 'echarts/core'
import type { LineSeriesOption, PieSeriesOption, GaugeSeriesOption } from 'echarts/charts'
import type {
  TooltipComponentOption,
  LegendComponentOption,
  GridComponentOption,
} from 'echarts/components'

echarts.use([
  LineChart,
  PieChart,
  GaugeChart,
  TooltipComponent,
  LegendComponent,
  GridComponent,
  CanvasRenderer,
])

/** 本项目实际用到的 option 组合类型（替代全量 echarts.EChartsOption） */
export type ECOption = ComposeOption<
  LineSeriesOption | PieSeriesOption | GaugeSeriesOption |
  TooltipComponentOption | LegendComponentOption | GridComponentOption
>

export { echarts }
export type { ECharts }
