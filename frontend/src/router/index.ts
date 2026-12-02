import { createRouter, createWebHistory } from 'vue-router'
import { getSessionToken } from '@/api/client'
import AuthView from '@/views/AuthView.vue'
import AboutView from '@/views/AboutView.vue'
import DrawView from '@/views/DrawView.vue'
import HomeView from '@/views/HomeView.vue'
import RosterView from '@/views/RosterView.vue'
import TournamentDetailView from '@/views/TournamentDetailView.vue'
import TournamentsView from '@/views/TournamentsView.vue'

const router = createRouter({
  history: createWebHistory(),
  routes: [
    { path: '/', component: HomeView },
    { path: '/about', component: AboutView },
    { path: '/login', component: AuthView },
    { path: '/roster', component: RosterView },
    { path: '/tournaments', component: TournamentsView },
    { path: '/tournaments/:id', component: TournamentDetailView },
    { path: '/divisions/:divisionId/draw', component: DrawView },
  ],
})

router.beforeEach((to) => {
  if (to.path !== '/login' && !getSessionToken()) return '/login'
  if (to.path === '/login' && getSessionToken()) return '/'
  return true
})

export default router
