<template>
  <div id="app" class="min-h-screen flex flex-col bg-gray-50">
    <Header v-if="showHeader" />
    <main class="flex-1">
      <router-view />
    </main>
    <Footer v-if="showHeader" />
  </div>
</template>

<script>
import axios from 'axios'
import Header from '@/components/Header.vue'
import Footer from '@/components/Footer.vue'

export default {
  name: 'App',
  components: { Header, Footer },
  computed: {
    showHeader() {
      return this.$route.name !== 'Login'
    }
  },
  beforeCreate() {
    this.$store.commit('initializeStore')
    const token = localStorage.getItem('accessToken')
    if (token) {
      axios.defaults.headers.common['Authorization'] = 'JWT ' + token
    } else {
      axios.defaults.headers.common['Authorization'] = ''
    }
  }
}
</script>
