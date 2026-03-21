import { createApp } from 'vue'
import App from './App.vue'
import router from './router'
import store from './store'
import { kamiuFavicon } from './assets/brandAssets.js'
import './assets/css/tailwind.css'
import './assets/css/interactions.css'

const favicon = document.querySelector('link[rel="icon"]')
if (favicon) favicon.href = kamiuFavicon

createApp(App).use(store).use(router).mount('#app')
