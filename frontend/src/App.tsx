import { useEffect, useState, type FormEvent } from 'react'
import './App.css'

type SettingsStatus = {
  jira_configured: boolean
  jira_missing: string[]
  groq_configured: boolean
  groq_missing: string[]
  jira_base_url: string
  jira_email: string
  groq_base_url: string
  phase2_verified: boolean
  generation_enabled: boolean
}

type EditableSettings = Pick<SettingsStatus, 'jira_base_url' | 'jira_email' | 'groq_base_url'>
type Page = 'generate' | 'settings'
type AppearanceMode = 'light' | 'dark'

const EMPTY_EDITABLE_SETTINGS: EditableSettings = {
  jira_base_url: '',
  jira_email: '',
  groq_base_url: '',
}

function StatusMark({ ready }: { ready: boolean }) {
  return <span className={`status-mark ${ready ? 'is-ready' : ''}`} aria-hidden="true" />
}

function App() {
  const [page, setPage] = useState<Page>('generate')
  const [issueKey, setIssueKey] = useState('')
  const [settings, setSettings] = useState<SettingsStatus | null>(null)
  const [loadError, setLoadError] = useState('')
  const [loading, setLoading] = useState(true)
  const [refreshKey, setRefreshKey] = useState(0)
  const [appearanceMode, setAppearanceMode] = useState<AppearanceMode>('light')
  const [editableSettings, setEditableSettings] = useState<EditableSettings>(EMPTY_EDITABLE_SETTINGS)
  const [savingSettings, setSavingSettings] = useState(false)
  const [settingsMessage, setSettingsMessage] = useState('')
  const [settingsSaveError, setSettingsSaveError] = useState('')
  const [generating, setGenerating] = useState(false)
  const [generationError, setGenerationError] = useState('')
  const [generatedPlan, setGeneratedPlan] = useState('')
  const [attachmentNames, setAttachmentNames] = useState<string[]>([])

  useEffect(() => {
    let active = true
    fetch('/api/settings')
      .then(async (response) => {
        if (!response.ok) {
          throw new Error('Settings service returned an error.')
        }
        const payload: unknown = await response.json()
        if (!isSettingsStatus(payload)) {
          throw new Error('Settings service returned an invalid response.')
        }
        if (active) {
          setSettings(payload)
          setEditableSettings({
            jira_base_url: payload.jira_base_url,
            jira_email: payload.jira_email,
            groq_base_url: payload.groq_base_url,
          })
          if (payload.jira_configured && payload.groq_configured) {
            fetch('/api/integrations/verify', { method: 'POST' })
              .then(async (response) => {
                if (!active) return
                const verifiedPayload: unknown = await response.json()
                if (response.ok && isSettingsStatus(verifiedPayload)) {
                  setSettings(verifiedPayload)
                }
              })
              .catch(() => undefined)
          }
        }
      })
      .catch(() => {
        if (active) {
          setSettings(null)
          setLoadError('Could not reach the local settings service. Start the API server and try again.')
        }
      })
      .finally(() => {
        if (active) {
          setLoading(false)
        }
      })
    return () => {
      active = false
    }
  }, [refreshKey])

  useEffect(() => {
    document.documentElement.dataset.theme = appearanceMode
  }, [appearanceMode])

  function retrySettings() {
    setLoadError('')
    setLoading(true)
    setRefreshKey((key) => key + 1)
  }

  async function saveSettings(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setSavingSettings(true)
    setSettingsMessage('')
    setSettingsSaveError('')
    try {
      const response = await fetch('/api/settings', {
        method: 'PUT',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(editableSettings),
      })
      if (!response.ok) {
        const payload: unknown = await response.json().catch(() => null)
        const detail =
          typeof payload === 'object' &&
          payload !== null &&
          'detail' in payload &&
          typeof payload.detail === 'string'
            ? payload.detail
            : 'Could not save settings. Check the URL and email fields.'
        throw new Error(detail)
      }

      const payload: unknown = await response.json()
      if (!isSettingsStatus(payload)) {
        throw new Error('Settings service returned an invalid response.')
      }
      setSettings(payload)
      setEditableSettings({
        jira_base_url: payload.jira_base_url,
        jira_email: payload.jira_email,
        groq_base_url: payload.groq_base_url,
      })
      setSettingsMessage('Connection settings saved locally.')
    } catch (error) {
      setSettingsSaveError(
        error instanceof Error ? error.message : 'Could not save settings.',
      )
    } finally {
      setSavingSettings(false)
    }
  }

  async function generateTestPlan() {
    setGenerating(true)
    setGenerationError('')
    setGeneratedPlan('')
    setAttachmentNames([])
    try {
      const response = await fetch('/api/generate', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ issue_key: issueKey.trim() }),
      })
      const payload: unknown = await response.json().catch(() => null)
      if (!response.ok) {
        const detail =
          typeof payload === 'object' &&
          payload !== null &&
          'detail' in payload &&
          typeof payload.detail === 'string'
            ? payload.detail
            : 'Could not generate the test plan.'
        throw new Error(detail)
      }
      if (
        typeof payload !== 'object' ||
        payload === null ||
        !('markdown' in payload) ||
        typeof payload.markdown !== 'string'
      ) {
        throw new Error('The generator returned an invalid response.')
      }
      setGeneratedPlan(payload.markdown)
      if (
        'attachments' in payload &&
        Array.isArray(payload.attachments)
      ) {
        setAttachmentNames(payload.attachments.filter((name): name is string => typeof name === 'string'))
      }
    } catch (error) {
      setGenerationError(error instanceof Error ? error.message : 'Could not generate the test plan.')
    } finally {
      setGenerating(false)
    }
  }

  const integrationsReady = Boolean(settings?.jira_configured && settings?.groq_configured)

  return (
    <div className="app-shell">
      <aside className="sidebar">
        <button className="brand" onClick={() => setPage('generate')} type="button" aria-label="Test Plan Studio home">
          <span className="brand-mark" aria-hidden="true">
            <svg viewBox="0 0 32 32" role="presentation">
              <path d="M8 16.5 13.2 22 24 10" />
              <path d="M16 3.5 27 8v7.5c0 6.5-4.3 10.4-11 13-6.7-2.6-11-6.5-11-13V8l11-4.5Z" />
            </svg>
          </span>
          <span className="brand-name">Test Plan<span>Studio</span></span>
        </button>

        <p className="sidebar-label">WORKSPACE</p>
        <nav className="main-nav" aria-label="Main navigation">
          <button
            className={`nav-item ${page === 'generate' ? 'active' : ''}`}
            onClick={() => setPage('generate')}
            type="button"
          >
            <span className="nav-icon">+</span>
            New test plan
          </button>
          <button
            className={`nav-item ${page === 'settings' ? 'active' : ''}`}
            onClick={() => setPage('settings')}
            type="button"
          >
            <span className="nav-icon settings-icon" aria-hidden="true">⚙</span>
            Settings
          </button>
        </nav>

        <div className="sidebar-bottom">
          <div className="sidebar-status-icon"><StatusMark ready={integrationsReady} /></div>
          <div>
            <p className="sidebar-status-title">{integrationsReady ? 'Configuration ready' : 'Setup in progress'}</p>
            <p className="sidebar-status-subtitle">Jira + Groq connection</p>
          </div>
        </div>
      </aside>

      <div className="main-column">
        <header className="topbar">
          <div className="breadcrumb">
            <span>Workspace</span>
            <span className="crumb-separator">/</span>
            <strong>{page === 'generate' ? 'New test plan' : 'Settings'}</strong>
          </div>
          <button className="topbar-settings" onClick={() => setPage('settings')} type="button">
            <span className="avatar">TP</span>
            <span>Local workspace</span>
          </button>
        </header>

        <main className="page-content">
          {page === 'generate' ? (
            <section className="generator-page">
              <div className="page-heading">
                <div>
                  <p className="eyebrow">JIRA AUTOMATION</p>
                  <h1>Turn requirements into<br /><span>ready-to-run test plans.</span></h1>
                  <p className="heading-copy">Start with a Jira issue. Get a clear, structured test plan based only on what the issue documents.</p>
                </div>
                <div className="heading-art" aria-hidden="true">
                  <div className="art-orbit orbit-one" />
                  <div className="art-orbit orbit-two" />
                  <div className="art-document">
                    <span /><span /><span /><i />
                  </div>
                  <div className="art-check">✓</div>
                </div>
              </div>

              <div className="workspace-grid">
                <section className="card issue-card" aria-labelledby="issue-heading">
                  <div className="card-topline">
                    <span className="step-number">01</span>
                    <span className="step-caption">SOURCE</span>
                  </div>
                  <h2 id="issue-heading">Choose a Jira issue</h2>
                  <p className="card-description">Uses the selected Jira issue and its attached documents. Comments and linked issues are excluded.</p>
                  <label htmlFor="issue-key">Jira issue key</label>
                  <div className="issue-input-wrap">
                    <span className="jira-symbol" aria-hidden="true">J</span>
                    <input
                      id="issue-key"
                      autoComplete="off"
                      placeholder="e.g. VWO-48"
                      value={issueKey}
                      onChange={(event) => setIssueKey(event.target.value.toUpperCase())}
                    />
                  </div>
                  <p className="field-hint">Enter the project key and issue number.</p>
                  <button
                    className="primary-button"
                    type="button"
                    disabled={!settings?.generation_enabled || !issueKey.trim() || generating}
                    onClick={generateTestPlan}
                  >
                    {generating ? 'Generating test plan…' : 'Generate test plan'}
                    <span aria-hidden="true">→</span>
                  </button>
                  <div className="locked-note">
                    <span aria-hidden="true">i</span>
                    {settings?.generation_enabled
                      ? 'Enter an issue key to generate a grounded test plan.'
                      : 'Generation unlocks after Jira and Groq are connected and verified.'}
                  </div>
                  {generationError && <div className="error-box" role="alert">{generationError}</div>}
                </section>

                <section className="card readiness-card" aria-labelledby="readiness-heading">
                  <div className="card-topline">
                    <span className="step-number step-muted">02</span>
                    <span className="step-caption">CONNECTIONS</span>
                    <button className="text-button" onClick={() => setPage('settings')} type="button">View settings <span aria-hidden="true">→</span></button>
                  </div>
                  <h2 id="readiness-heading">Your workspace</h2>
                  <p className="card-description">Both services must be configured and verified before generation is available.</p>
                  {loading ? (
                    <div className="loading-row">Checking local configuration…</div>
                  ) : loadError ? (
                    <div className="error-box" role="alert">
                      <p>{loadError}</p>
                      <button className="text-button" onClick={retrySettings} type="button">Retry</button>
                    </div>
                  ) : (
                    <div className="service-list">
                      <div className="service-row">
                        <div className="service-logo jira-logo">J</div>
                        <div className="service-info"><strong>Jira</strong><span>{settings?.jira_configured ? 'Configuration found' : 'Configuration incomplete'}</span></div>
                        <StatusMark ready={Boolean(settings?.jira_configured)} />
                      </div>
                      <div className="service-row">
                        <div className="service-logo groq-logo">G</div>
                        <div className="service-info"><strong>Groq</strong><span>{settings?.groq_configured ? 'Configuration found' : 'Configuration incomplete'}</span></div>
                        <StatusMark ready={Boolean(settings?.groq_configured)} />
                      </div>
                    </div>
                  )}
                  <div className={`verification-banner ${settings?.phase2_verified ? 'verified' : ''}`}>
                    <span className="verification-icon" aria-hidden="true">{settings?.phase2_verified ? '✓' : '!'}</span>
                    <div><strong>{settings?.phase2_verified ? 'Connections verified' : 'Verification required'}</strong><span>Credentials are never sent to the browser.</span></div>
                  </div>
                </section>
              </div>

              {generatedPlan && (
                <section className="card generated-plan" aria-labelledby="generated-plan-heading">
                  <div className="generated-plan-header">
                    <div>
                      <p className="eyebrow">GENERATED RESULT</p>
                      <h2 id="generated-plan-heading">{issueKey.trim().toUpperCase()} Test Plan</h2>
                    </div>
                    <button
                      className="download-button"
                      type="button"
                      onClick={() => {
                        const blob = new Blob([generatedPlan], { type: 'text/markdown;charset=utf-8' })
                        const url = URL.createObjectURL(blob)
                        const link = document.createElement('a')
                        link.href = url
                        link.download = `${issueKey.trim().toUpperCase()}-test-plan.md`
                        link.click()
                        URL.revokeObjectURL(url)
                      }}
                    >
                      Download Markdown
                    </button>
                  </div>
                  {attachmentNames.length > 0 && (
                    <div className="attachment-list" aria-label="Documents used">
                      {attachmentNames.map((name) => (
                        <span key={name}>{name}</span>
                      ))}
                    </div>
                  )}
                  <pre className="plan-content">{generatedPlan}</pre>
                </section>
              )}

              <div className="principle-note">
                <span className="principle-icon" aria-hidden="true">✦</span>
                <p><strong>Grounded in your requirements.</strong> The generator won’t invent behavior. Anything not specified in the Jira issue will be marked <code>Not specified</code>.</p>
              </div>
            </section>
          ) : (
            <section className="settings-page">
              <div className="settings-heading">
                <p className="eyebrow">WORKSPACE CONFIGURATION</p>
                <h1>Settings</h1>
                <p>Configure integrations on this machine. Secret values stay in the local server environment and are never shown here.</p>
              </div>
              {loading ? (
                <div className="card loading-card">Checking local configuration…</div>
              ) : loadError ? (
                <div className="error-box settings-error" role="alert">
                  <p>{loadError}</p>
                  <button className="text-button" onClick={retrySettings} type="button">Retry</button>
                </div>
              ) : (
                <div className="settings-list">
                  <section className="card appearance-card" aria-labelledby="appearance-heading">
                    <div className="appearance-copy">
                      <h2 id="appearance-heading">Appearance</h2>
                      <p>Choose how Test Plan Studio looks on this device.</p>
                    </div>
                    <div className="appearance-toggle" role="group" aria-label="Appearance mode">
                      <button
                        className={appearanceMode === 'light' ? 'selected' : ''}
                        type="button"
                        aria-pressed={appearanceMode === 'light'}
                        onClick={() => setAppearanceMode('light')}
                      >
                        Light
                      </button>
                      <button
                        className={appearanceMode === 'dark' ? 'selected' : ''}
                        type="button"
                        aria-pressed={appearanceMode === 'dark'}
                        onClick={() => setAppearanceMode('dark')}
                      >
                        Dark
                      </button>
                    </div>
                  </section>
                  <form className="connection-settings-form" onSubmit={saveSettings}>
                    <section className="card settings-card">
                      <div className="settings-card-icon jira-logo">J</div>
                      <div className="settings-card-body">
                        <div className="settings-card-title"><h2>Jira</h2><StatusPill ready={Boolean(settings?.jira_configured)} /></div>
                        <p>The base URL and email are editable here. Keep the Jira API token in the local <code>.env</code> file.</p>
                        <div className="editable-fields">
                          <label className="editable-field">
                            <span>Jira base URL</span>
                            <input
                              autoComplete="url"
                              type="url"
                              value={editableSettings.jira_base_url}
                              onChange={(event) => setEditableSettings({ ...editableSettings, jira_base_url: event.target.value })}
                              placeholder="https://your-site.atlassian.net"
                              required
                            />
                          </label>
                          <label className="editable-field">
                            <span>Jira email</span>
                            <input
                              autoComplete="email"
                              type="email"
                              value={editableSettings.jira_email}
                              onChange={(event) => setEditableSettings({ ...editableSettings, jira_email: event.target.value })}
                              placeholder="name@example.com"
                              required
                            />
                          </label>
                        </div>
                        <ConfigField name="JIRA_API_TOKEN" present={Boolean(settings && !settings.jira_missing.includes('JIRA_API_TOKEN'))} secret />
                      </div>
                    </section>
                    <section className="card settings-card">
                      <div className="settings-card-icon groq-logo">G</div>
                      <div className="settings-card-body">
                        <div className="settings-card-title"><h2>Groq</h2><StatusPill ready={Boolean(settings?.groq_configured)} /></div>
                        <p>The API key stays in local <code>.env</code>. The app will select an available model automatically.</p>
                        <div className="editable-fields">
                          <label className="editable-field">
                            <span>Groq API base URL <small>(optional)</small></span>
                            <input
                              autoComplete="url"
                              type="url"
                              value={editableSettings.groq_base_url}
                              onChange={(event) => setEditableSettings({ ...editableSettings, groq_base_url: event.target.value })}
                              placeholder="Use the default Groq API endpoint"
                            />
                          </label>
                        </div>
                        <ConfigField name="GROQ_API_KEY" present={Boolean(settings && !settings.groq_missing.includes('GROQ_API_KEY'))} secret />
                      </div>
                    </section>
                    <div className="settings-save-row">
                      <span className="settings-save-message" role="status">{settingsMessage}</span>
                      <button className="primary-button settings-save-button" type="submit" disabled={savingSettings}>
                        {savingSettings ? 'Saving…' : 'Save connection settings'}
                      </button>
                    </div>
                    {settingsSaveError && <div className="error-box" role="alert">{settingsSaveError}</div>}
                  </form>
                  <div className="settings-info"><span aria-hidden="true">i</span><p>Editable non-secret settings are saved to the local <code>.env</code> by the API. API keys and tokens are never sent to the browser. The Groq model field has been removed; model selection will use the models available to your account.</p></div>
                </div>
              )}
            </section>
          )}
        </main>
      </div>
    </div>
  )
}

function ConfigField({ name, present, secret = false }: { name: string; present: boolean; secret?: boolean }) {
  return (
    <div className="config-field">
      <span>{name}{secret ? ' · secret' : ''}</span>
      <strong className={present ? 'field-present' : 'field-missing'}>{present ? 'Configured' : 'Missing'}</strong>
    </div>
  )
}

function isSettingsStatus(value: unknown): value is SettingsStatus {
  return (
    typeof value === 'object' &&
    value !== null &&
    'jira_configured' in value &&
    typeof value.jira_configured === 'boolean' &&
    'jira_missing' in value &&
    Array.isArray(value.jira_missing) &&
    value.jira_missing.every((field) => typeof field === 'string') &&
    'groq_configured' in value &&
    typeof value.groq_configured === 'boolean' &&
    'groq_missing' in value &&
    Array.isArray(value.groq_missing) &&
    value.groq_missing.every((field) => typeof field === 'string') &&
    'jira_base_url' in value &&
    typeof value.jira_base_url === 'string' &&
    'jira_email' in value &&
    typeof value.jira_email === 'string' &&
    'groq_base_url' in value &&
    typeof value.groq_base_url === 'string' &&
    'phase2_verified' in value &&
    typeof value.phase2_verified === 'boolean' &&
    'generation_enabled' in value &&
    typeof value.generation_enabled === 'boolean'
  )
}

function StatusPill({ ready }: { ready: boolean }) {
  return <span className={`status-pill ${ready ? 'pill-ready' : ''}`}><StatusMark ready={ready} />{ready ? 'Configured' : 'Needs setup'}</span>
}

export default App
