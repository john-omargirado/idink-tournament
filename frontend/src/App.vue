<script setup lang="ts">
import { onBeforeUnmount, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import { clearSessionToken, getSessionToken } from '@/api/client'
import { logout } from '@/api/auth'
import { t } from '@/i18n'

document.title = t('app.title')
const router = useRouter()

function handleAuthExpired(): void {
  clearSessionToken()
  void router.push('/login')
}

async function signOut(): Promise<void> {
  try {
    await logout()
  } finally {
    clearSessionToken()
    await router.push('/login')
  }
}

onMounted(() => window.addEventListener('auth-expired', handleAuthExpired))
onBeforeUnmount(() => window.removeEventListener('auth-expired', handleAuthExpired))
</script>

<template>
  <div class="app-shell">
    <header class="app-header border-b">
      <nav class="mx-auto flex max-w-5xl items-center justify-between px-6 py-4">
        <RouterLink class="shrink-0" to="/">
          <img
            class="app-logo"
            src="@/assets/idink-logo.png"
            :alt="t('app.title')"
          />
        </RouterLink>
        <div class="flex gap-5">
          <RouterLink to="/">{{ t('nav.home') }}</RouterLink>
          <template v-if="getSessionToken()">
            <RouterLink to="/roster">{{ t('nav.roster') }}</RouterLink>
            <RouterLink to="/tournaments">{{ t('nav.tournaments') }}</RouterLink>
            <button type="button" class="btn btn-outline" @click="signOut">
              {{ t('nav.logout') }}
            </button>
          </template>
          <RouterLink v-else to="/about">{{ t('nav.about') }}</RouterLink>
        </div>
      </nav>
    </header>
    <main class="mx-auto max-w-5xl px-6 py-10">
      <RouterView />
    </main>
  </div>
</template>
