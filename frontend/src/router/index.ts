import { createRouter, createWebHistory } from 'vue-router'
import { getSessionToken } from '@/api/client'
import AuditView from '@/views/AuditView.vue'
import AuthView from '@/views/AuthView.vue'
import AboutView from '@/views/AboutView.vue'
import CourtBoardView from '@/views/CourtBoardView.vue'
import DivisionView from '@/views/DivisionView.vue'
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
    { path: '/tournaments/:id/audit', component: AuditView },
    { path: '/tournaments/:id/courts', component: CourtBoardView },
    { path: '/divisions/:divisionId', component: DivisionView },
    { path: '/divisions/:divisionId/draw', component: DrawView },
  ],
})

router.beforeEach((to) => {
  if (to.path !== '/login' && !getSessionToken()) return '/login'
  if (to.path === '/login' && getSessionToken()) return '/'
  return true
})

export default router
