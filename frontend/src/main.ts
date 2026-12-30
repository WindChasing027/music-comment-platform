import { createApp } from 'vue'
import { createPinia } from 'pinia'
import { createBootstrap } from 'bootstrap-vue-next'
import ToastPlugin from 'vue-toast-notification'

import App from './App.vue'
import router from './router'
import { vSafeHtml } from './directives/safeHtml'

import 'bootstrap/dist/css/bootstrap.css'
import 'bootstrap-vue-next/dist/bootstrap-vue-next.css'
import 'vue-toast-notification/dist/theme-bootstrap.css'
import '@fortawesome/fontawesome-free/css/all.css'
import 'line-awesome/dist/line-awesome/css/line-awesome.css'
import 'animate.css'
import './styles/theme.scss'

const app = createApp(App)

app.config.errorHandler = (err, instance, info) => {
  console.error('Vue Error:', err, info)
}

window.addEventListener('unhandledrejection', (event) => {
  console.error('Unhandled rejection:', event.reason)
})

const pinia = createPinia()
app.use(pinia)
app.use(router)
app.use(createBootstrap())
app.use(ToastPlugin, {
  position: 'top-right',
  duration: 5000,
  dismissible: true,
})

app.directive('safe-html', vSafeHtml)

router.isReady().then(() => {
  app.mount('#app')
})
