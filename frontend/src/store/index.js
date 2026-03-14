import { createStore } from 'vuex'

export default createStore({
  state: {
    isLogin: false
  },
  getters: {},
  mutations: {
    initializeStore(state) {
      state.isLogin = !!localStorage.getItem('accessToken')
    },
    setLoginStatus(state, status) {
      state.isLogin = status
    }
  },
  actions: {},
  modules: {}
})
