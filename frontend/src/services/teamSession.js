const TEAM_TOKEN_KEY = 'team_token'

export function saveTeamToken(token) {
  localStorage.setItem(TEAM_TOKEN_KEY, token)
}

export function getTeamToken() {
  return localStorage.getItem(TEAM_TOKEN_KEY)
}

export function clearTeamToken() {
  localStorage.removeItem(TEAM_TOKEN_KEY)
}
