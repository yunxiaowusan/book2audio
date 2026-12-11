/// <reference types="vite/client" />

declare module '*.vue' {
  import type { DefineComponent } from 'vue'
  const component: DefineComponent<{}, {}, any>
  export default component
}

/**
 * Element Plus 中文语言包
 * dist 产物未随包提供类型声明，此处补一个指向 es 产物的精确类型
 */
declare module 'element-plus/dist/locale/zh-cn.mjs' {
  const locale: typeof import('element-plus/es/locale/lang/zh-cn').default
  export default locale
}
