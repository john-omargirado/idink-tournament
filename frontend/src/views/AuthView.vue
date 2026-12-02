<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { ApiError } from '@/api/client'
import { getAuthStatus, login, recoverPin, setupPin } from '@/api/auth'
import { t } from '@/i18n'

type AuthMode = 'login' | 'setup' | 'recover'

const router = useRouter()
const mode = ref<AuthMode>('login')
const pin = ref('')
const recoveryCode = ref('')
const firstTimeSetup = ref(false)
const loading = ref(true)
const busy = ref(false)
const error = ref('')
const recoveryResult = ref('')

onMounted(async () => {
  try {
    const status = await getAuthStatus()
    firstTimeSetup.value = !status.setup_complete
    mode.value = status.setup_complete ? 'login' : 'setup'
  } catch (reason) {
    error.value = t('common.error') + messageOf(reason)
  } finally {
    loading.value = false
  }
})

async function submit(): Promise<void> {
  error.value = ''
  busy.value = true
  try {
    if (mode.value === 'setup') {
      const result = await setupPin(pin.value)
      recoveryResult.value = result.recovery_code
      firstTimeSetup.value = false
      mode.value = 'login'
      pin.value = ''
      return
    }
    if (mode.value === 'recover') {
      await recoverPin(recoveryCode.value, pin.value)
      recoveryResult.value = t('auth.recoveryReady')
      mode.value = 'login'
      recoveryCode.value = ''
      pin.value = ''
      return
    }
    await login(pin.value)
    await router.push('/')
  } catch (reason) {
    error.value = t('common.error') + messageOf(reason)
  } finally {
    busy.value = false
  }
}

function messageOf(reason: unknown): string {
  return reason instanceof ApiError ? reason.message : String(reason)
}
</script>

<template>
  <section class="mx-auto max-w-md rounded-xl border border-slate-200 bg-white p-8 shadow-sm">
    <h1 class="text-2xl font-semibold">
      {{ mode === 'setup' ? t('auth.setup') : mode === 'recover' ? t('auth.recover') : t('auth.login') }}
    </h1>
    <p v-if="loading" class="mt-5">{{ t('auth.loading') }}</p>
    <template v-else>
      <div v-if="recoveryResult" class="mt-5 rounded-lg bg-emerald-50 p-4 text-emerald-900">
        <p>{{ recoveryResult === t('auth.recoveryReady') ? recoveryResult : t('auth.setupComplete') }}</p>
        <code v-if="recoveryResult !== t('auth.recoveryReady')" class="mt-2 block break-all font-mono">
          {{ recoveryResult }}
        </code>
      </div>
      <form class="mt-5 grid gap-4" @submit.prevent="submit">
        <label v-if="mode === 'recover'" class="grid gap-1">
          <span>{{ t('auth.recoveryCode') }}</span>
          <input v-model="recoveryCode" autocomplete="one-time-code" required class="rounded border p-2" />
        </label>
        <label class="grid gap-1">
          <span>{{ t('auth.pin') }}</span>
          <input
            v-model="pin"
            type="password"
            inputmode="numeric"
            pattern="[0-9]{4,12}"
            minlength="4"
            maxlength="12"
            required
            autocomplete="current-password"
            class="rounded border p-2"
          />
        </label>
        <p v-if="error" role="alert" class="text-red-700">{{ error }}</p>
        <button class="rounded bg-blue-700 px-4 py-2 font-medium text-white disabled:opacity-50" :disabled="busy">
          {{
            mode === 'setup'
              ? t('auth.submitSetup')
              : mode === 'recover'
                ? t('auth.submitRecover')
                : t('auth.submitLogin')
          }}
        </button>
      </form>
      <button
        v-if="!firstTimeSetup && mode === 'login'"
        type="button"
        class="mt-4 text-sm text-blue-700 underline"
        @click="mode = 'recover'; recoveryResult = ''; error = ''"
      >
        {{ t('auth.toRecover') }}
      </button>
      <button
        v-if="mode === 'recover'"
        type="button"
        class="mt-4 text-sm text-blue-700 underline"
        @click="mode = 'login'; error = ''"
      >
        {{ t('auth.toLogin') }}
      </button>
    </template>
  </section>
</template>
