// import { createApp } from 'vue'
// import { createPinia } from 'pinia'

// import App from './App.vue'
// import router from './router'

// const app = createApp(App)

// app.use(createPinia())
// app.use(router)

// app.mount('#app')


// import { createApp } from 'vue'
// import App from './App.vue'
// import router from './router'

// const app = createApp(App)
// app.use(router)
// app.mount('#app')


// src/main.js
import { createApp } from 'vue'
import { createPinia } from 'pinia' // 引入 Pinia
import App from './App.vue'
import router from './router'

const app = createApp(App)
app.use(createPinia()) // 注册 Pinia 到应用
app.use(router)
app.mount('#app')