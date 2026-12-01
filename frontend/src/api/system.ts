export interface AboutResponse {
  version: string
  schema_version: number
  changelog: string
}

export async function getAbout(): Promise<AboutResponse> {
  const response = await fetch('/api/system/about')
  if (!response.ok) {
    throw new Error(`About request failed with status ${response.status}.`)
  }
  return response.json() as Promise<AboutResponse>
}
