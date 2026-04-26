import { useState, useEffect, useCallback, useRef } from 'react'
import {
  Settings, Command, Mic, ShieldCheck, Plus, Trash2, FileJson,
  FolderOpen, Keyboard, Layers, X, Sun, Moon, Terminal, Brain, Edit2, Check, Search,
  BarChart3, AlertTriangle, TrendingUp, Lightbulb
} from 'lucide-react'

// ---------------------------------------------------------------------------
// pywebview bridge
// ---------------------------------------------------------------------------
function callApi(method, ...args) {
  return new Promise((resolve, reject) => {
    const attempt = (retries) => {
      if (retries <= 0) { reject(new Error(`pywebview not ready (${method})`)); return }
      if (window.pywebview?.api?.[method]) {
        try {
          const r = window.pywebview.api[method](...args)
          r?.then ? r.then(resolve).catch(reject) : resolve(r)
        } catch (e) { reject(e) }
      } else { setTimeout(() => attempt(retries - 1), 150) }
    }
    attempt(40)
  })
}

// ---------------------------------------------------------------------------
// Keyboard capture
// ---------------------------------------------------------------------------
function useKeyCapture(onCapture) {
  const capturing = useRef(false)
  const startCapture = useCallback((el) => {
    if (!el || capturing.current) return
    capturing.current = true
    const onKeyDown = (e) => {
      e.preventDefault()
      const parts = []
      if (e.ctrlKey)  parts.push('Ctrl')
      if (e.altKey)   parts.push('Alt')
      if (e.shiftKey) parts.push('Shift')
      if (e.metaKey)  parts.push('Win')
      const key = e.key
      if (['Control','Alt','Shift','Meta'].includes(key)) return
      parts.push(key.length === 1 ? key.toUpperCase() : key)
      onCapture(parts.join('+'))
      stop()
    }
    const stop = () => {
      el.removeEventListener('keydown', onKeyDown)
      el.removeEventListener('blur', stop)
      capturing.current = false
    }
    el.addEventListener('keydown', onKeyDown)
    el.addEventListener('blur', stop)
  }, [onCapture])
  return { startCapture }
}

// ---------------------------------------------------------------------------
// HotkeyInput
// ---------------------------------------------------------------------------
function HotkeyInput({ value, onChange, type = 'hotkey', dark }) {
  const [capturing, setCapturing] = useState(false)
  const inputRef = useRef(null)
  const { startCapture } = useKeyCapture((combo) => { onChange(combo); setCapturing(false) })
  const base = dark ? 'bg-slate-900 border-slate-700 text-slate-200' : 'bg-slate-50 border-slate-200 text-slate-800'

  if (type === 'voice') {
    return (
      <div className="relative">
        <div className="absolute inset-y-0 left-0 pl-3 flex items-center pointer-events-none"><Mic className="w-4 h-4 text-slate-400" /></div>
        <input type="text" value={value} onChange={e => onChange(e.target.value)} placeholder="Например: Открой игру"
          className={`w-full pl-9 pr-3 py-2 border rounded-lg text-sm focus:outline-none focus:ring-2 focus:ring-blue-500/50 transition-all ${base}`} />
      </div>
    )
  }

  return (
    <div className="relative">
      <div className="absolute inset-y-0 left-0 pl-3 flex items-center pointer-events-none"><Keyboard className="w-4 h-4 text-slate-400" /></div>
      <input ref={inputRef} type="text" value={capturing ? '' : value} onChange={e => onChange(e.target.value)}
        onFocus={() => { setCapturing(true); startCapture(inputRef.current) }}
        onBlur={() => setCapturing(false)}
        placeholder={capturing ? '⌨ Нажмите клавиши...' : 'Кликните и нажмите'} readOnly={capturing}
        className={`w-full pl-9 pr-3 py-2 border rounded-lg text-sm focus:outline-none transition-all ${
          capturing ? 'bg-blue-50 border-blue-400 ring-2 ring-blue-500/30 text-blue-700 placeholder-blue-400'
                    : `${base} focus:ring-2 focus:ring-blue-500/50 focus:border-blue-500`}`} />
    </div>
  )
}

// ---------------------------------------------------------------------------
// UnrecognizedModal — pops up when voice command is not recognized
// ---------------------------------------------------------------------------
function UnrecognizedModal({ phrase, options, onSave, onDismiss, dark }) {
  const [selected, setSelected] = useState(null)
  const [filter, setFilter] = useState('')
  const [confirmed, setConfirmed] = useState(false)
  const [searchQuery, setSearchQuery] = useState('')
  const [step, setStep] = useState(1)

  const groups = [...new Set(options.map(o => o.group))]
  const filtered = options.filter(o =>
    o.label.toLowerCase().includes(filter.toLowerCase()) ||
    o.group.toLowerCase().includes(filter.toLowerCase())
  )

  const handleSelectAction = (opt) => {
    setSelected(opt)
    if (opt.type === 'search') {
      setSearchQuery(phrase)
      setStep(2)
    }
  }

  const handleSave = async () => {
    if (!selected) return
    setConfirmed(true)
    if (selected.type === 'search') {
      const query = searchQuery.trim() || phrase
      await onSave(phrase, 'search', query, `Найти: ${query}`)
    } else {
      await onSave(phrase, selected.type, selected.data, selected.label)
    }
    setTimeout(onDismiss, 800)
  }

  const surface = dark ? 'bg-slate-900 border-slate-700' : 'bg-white border-slate-200'
  const inp = dark ? 'bg-slate-800 border-slate-700 text-slate-200' : 'bg-slate-50 border-slate-200'

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4" style={{backdropFilter:'blur(4px)', background:'rgba(0,0,0,0.6)'}}>
      <div className={`w-full max-w-lg rounded-2xl border shadow-2xl overflow-hidden ${surface}`}>

        {/* Header */}
        <div className="bg-yellow-500/10 border-b border-yellow-500/20 px-5 py-4 flex items-start justify-between">
          <div>
            <div className="flex items-center gap-2 mb-1">
              <Brain className="w-5 h-5 text-yellow-400" />
              <span className="font-semibold text-yellow-300">Не распознана команда</span>
            </div>
            <p className={`text-sm ${dark ? 'text-slate-400' : 'text-slate-500'}`}>
              Сказано: <span className="font-mono text-yellow-300 font-medium">"{phrase}"</span>
            </p>
          </div>
          <button onClick={onDismiss} className={`p-1.5 rounded-lg transition-colors ${dark ? 'text-slate-500 hover:bg-slate-800' : 'text-slate-400 hover:bg-slate-100'}`}>
            <X className="w-4 h-4" />
          </button>
        </div>

        {/* Step 1 — choose action */}
        {step === 1 && (<>
          <div className="px-5 pt-4 pb-2">
            <input type="text" value={filter} onChange={e => setFilter(e.target.value)}
              placeholder="Поиск действия..."
              className={`w-full border rounded-lg px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500/50 ${inp}`}
            />
          </div>
          <div className="px-5 pb-4 max-h-64 overflow-y-auto flex flex-col gap-1">
            {groups.map(group => {
              const groupItems = filtered.filter(o => o.group === group)
              if (groupItems.length === 0) return null
              return (
                <div key={group}>
                  <p className="text-xs font-medium text-slate-500 px-2 py-1 mt-2">{group}</p>
                  {groupItems.map((opt, i) => (
                    <button key={i} onClick={() => handleSelectAction(opt)}
                      className={`w-full text-left px-3 py-2 rounded-lg text-sm transition-colors flex items-center gap-2 ${
                        selected?.data === opt.data && selected?.type === opt.type
                          ? 'bg-blue-500/20 border border-blue-500/40 text-blue-300'
                          : dark ? 'hover:bg-slate-800 text-slate-300' : 'hover:bg-slate-50 text-slate-700'
                      }`}>
                      <span className="flex-1">{opt.label}</span>
                      {selected?.data === opt.data && selected?.type === opt.type && <Check className="w-4 h-4 text-blue-400" />}
                    </button>
                  ))}
                </div>
              )
            })}
            {filtered.length === 0 && <p className="text-slate-500 text-sm text-center py-4">Ничего не найдено</p>}
          </div>
          <div className={`px-5 py-4 border-t flex gap-2 justify-end ${dark ? 'border-slate-700' : 'border-slate-200'}`}>
            <button onClick={onDismiss} className={`px-4 py-2 rounded-lg text-sm font-medium transition-colors ${dark ? 'text-slate-400 hover:bg-slate-800' : 'text-slate-500 hover:bg-slate-100'}`}>
              Игнорировать
            </button>
            <button onClick={handleSave} disabled={!selected}
              className={`px-4 py-2 rounded-lg text-sm font-medium transition-all flex items-center gap-2 ${
                confirmed ? 'bg-green-500 text-white' :
                selected ? 'bg-blue-500 hover:bg-blue-600 text-white' :
                'bg-slate-300 text-slate-500 cursor-not-allowed'
              }`}>
              {confirmed ? <><Check className="w-4 h-4" /> Сохранено!</> : 'Запомнить'}
            </button>
          </div>
        </>)}

        {/* Step 2 — search query input */}
        {step === 2 && (<>
          <div className="px-5 py-4">
            <div className="flex items-center gap-2 mb-3">
              <Search className="w-5 h-5 text-blue-400" />
              <span className="font-semibold text-blue-300">Найти в Google</span>
            </div>
            <p className={`text-sm mb-3 ${dark ? 'text-slate-400' : 'text-slate-500'}`}>
              Что точнее вы хотите найти когда говорите <span className="font-mono text-yellow-300">"{phrase}"</span>?
            </p>
            <input type="text" value={searchQuery} onChange={e => setSearchQuery(e.target.value)} autoFocus
              placeholder="Введите запрос..."
              onKeyDown={e => e.key === 'Enter' && searchQuery.trim() && handleSave()}
              className={`w-full border rounded-lg px-4 py-2.5 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500/50 ${inp}`}
            />
          </div>
          <div className={`px-5 py-4 border-t flex gap-2 justify-between ${dark ? 'border-slate-700' : 'border-slate-200'}`}>
            <button onClick={() => { setStep(1); setSelected(null) }} className={`px-4 py-2 rounded-lg text-sm font-medium transition-colors ${dark ? 'text-slate-400 hover:bg-slate-800' : 'text-slate-500 hover:bg-slate-100'}`}>
              Назад
            </button>
            <button onClick={handleSave} disabled={!searchQuery.trim()}
              className={`px-4 py-2 rounded-lg text-sm font-medium transition-all flex items-center gap-2 ${
                confirmed ? 'bg-green-500 text-white' :
                searchQuery.trim() ? 'bg-blue-500 hover:bg-blue-600 text-white' :
                'bg-slate-300 text-slate-500 cursor-not-allowed'
              }`}>
              {confirmed ? <><Check className="w-4 h-4" /> Сохранено!</> : 'Запомнить'}
            </button>
          </div>
        </>)}
      </div>
    </div>
  )
}

// ---------------------------------------------------------------------------
// Constants
// ---------------------------------------------------------------------------
const DEFAULT_CONFIG = { hotkeys: [], classes: [], voice: [], whitelist: [], macros: [], learned_commands: [] }

const TABS = [
  { id: 'hotkeys',   label: 'Горячие клавиши', icon: Command,     triggerLabel: 'Сочетание клавиш',  triggerType: 'hotkey' },
  { id: 'classes',   label: 'Классы',           icon: Layers,      triggerLabel: null,                triggerType: null     },
  { id: 'voice',     label: 'Голос',            icon: Mic,         triggerLabel: 'Голосовая команда', triggerType: 'voice'  },
  { id: 'whitelist', label: 'Белый список',     icon: ShieldCheck, triggerLabel: null,                triggerType: null     },
  { id: 'learning',  label: 'Обучение',         icon: Brain,       triggerLabel: null,                triggerType: null     },
  { id: 'analytics', label: 'Аналитика',        icon: BarChart3,   triggerLabel: null,                triggerType: null     },
  { id: 'logs',      label: 'Логи',             icon: Terminal,    triggerLabel: null,                triggerType: null     },
]

// ---------------------------------------------------------------------------
// App
// ---------------------------------------------------------------------------
export default function App() {
  const [activeTab, setActiveTab]             = useState('hotkeys')
  const [showJson, setShowJson]               = useState(false)
  const [isDark, setIsDark]                   = useState(true)
  const [config, setConfig]                   = useState(DEFAULT_CONFIG)
  const [loading, setLoading]                 = useState(true)
  const [error, setError]                     = useState(null)
  const [isCreatingClass, setIsCreatingClass] = useState(false)
  const [newClassName, setNewClassName]       = useState('')
  const [newClassTrigger, setNewClassTrigger] = useState('')
  const [logs, setLogs]                       = useState([
    { id: 'init1', time: new Date().toLocaleTimeString(), message: 'Kotak запущен', type: 'success' },
  ])
  // Unrecognized command modal state
  const [unrecognizedModal, setUnrecognizedModal] = useState(null) // { phrase, options }
  // Learning tab — editing state
  const [editingId, setEditingId]             = useState(null)
  const [editPhrase, setEditPhrase]           = useState('')
  const [analytics, setAnalytics]             = useState(null)
  const saveTimerRef                          = useRef(null)

  // ── Helpers exposed to Python ─────────────────────────────────────────────
  const addLog = useCallback((message, type = 'info') => {
    setLogs(prev => [{
      id: Date.now().toString() + Math.random(),
      time: new Date().toLocaleTimeString(),
      message, type,
    }, ...prev].slice(0, 500))
  }, [])

  useEffect(() => {
    window.kotakAddLog = addLog
    // Called by Python when voice command is unrecognized
    window.kotakUnrecognized = (phrase, options) => {
      setUnrecognizedModal({ phrase, options })
      addLog(`Не распознана команда: "${phrase}"`, 'warning')
    }
  }, [addLog])

  // ── Load analytics on tab switch ──────────────────────────────────────────
  useEffect(() => {
    if (activeTab !== 'analytics') return
    callApi('get_analytics').then(setAnalytics).catch(() => {})
  }, [activeTab])

  // ── Load config ───────────────────────────────────────────────────────────
  useEffect(() => {
    const load = async () => {
      try {
        const cfg = await callApi('get_config')
        setConfig({ ...DEFAULT_CONFIG, ...(cfg || {}) })
        addLog('Конфигурация загружена', 'success')
      } catch (e) {
        setError('Не удалось загрузить конфиг.')
        addLog('Ошибка загрузки конфига', 'error')
      } finally { setLoading(false) }
    }
    if (window.pywebview) load()
    else { window.addEventListener('pywebviewready', load, { once: true }); return () => window.removeEventListener('pywebviewready', load) }
  }, [])

  // ── Save ──────────────────────────────────────────────────────────────────
  const saveNow = useCallback(async (next) => {
    try { await callApi('save_config', next) } catch (e) { console.error(e) }
  }, [])

  const saveDebounced = useCallback((next) => {
    clearTimeout(saveTimerRef.current)
    saveTimerRef.current = setTimeout(() => saveNow(next), 400)
  }, [saveNow])

  // ── Add program ───────────────────────────────────────────────────────────
  const handleAddClick = async (classId = null) => {
    try {
      const result = await callApi('open_file_dialog')
      if (!result) return
      const newItem = { id: Date.now().toString(), name: result.name, path: result.path, trigger: '' }
      setConfig(prev => {
        let next
        if (activeTab === 'classes' && classId) {
          next = { ...prev, classes: prev.classes.map(c => c.id === classId ? { ...c, items: [...c.items, newItem] } : c) }
        } else {
          next = { ...prev, [activeTab]: [...(prev[activeTab] || []), newItem] }
        }
        saveNow(next); return next
      })
      addLog(`Добавлена: ${result.name}`, 'success')
    } catch (e) { console.error(e) }
  }

  // ── Class actions ─────────────────────────────────────────────────────────
  const handleCreateClass = () => {
    if (!newClassName.trim()) return
    const classId = 'class_' + Date.now()
    const newClass = { id: classId, name: newClassName.trim(), items: [], trigger: newClassTrigger.trim() }
    const voiceEntry = { id: 'voice_class_' + classId, name: `Класс: ${newClassName.trim()}`, path: '__class__' + classId, trigger: newClassTrigger.trim(), classId, isClass: true }
    setConfig(prev => {
      const next = { ...prev, classes: [...prev.classes, newClass], voice: [...prev.voice, voiceEntry] }
      saveNow(next); return next
    })
    addLog(`Создан класс: "${newClassName.trim()}"`, 'success')
    setNewClassName(''); setNewClassTrigger(''); setIsCreatingClass(false)
  }

  const removeClass = (classId) => {
    const cls = config.classes.find(c => c.id === classId)
    if (cls) addLog(`Удалён класс: "${cls.name}"`, 'warning')
    setConfig(prev => {
      const next = { ...prev, classes: prev.classes.filter(c => c.id !== classId), voice: prev.voice.filter(v => v.classId !== classId) }
      saveNow(next); return next
    })
  }

  // ── Item actions ──────────────────────────────────────────────────────────
  const removeItem = (id, classId = null) => {
    setConfig(prev => {
      let next
      if (classId) {
        next = { ...prev, classes: prev.classes.map(c => c.id === classId ? { ...c, items: c.items.filter(i => i.id !== id) } : c) }
      } else {
        next = { ...prev, [activeTab]: prev[activeTab].filter(i => i.id !== id) }
      }
      saveNow(next); return next
    })
  }

  const updateTrigger = (id, value, classId = null) => {
    setConfig(prev => {
      let next
      if (classId) {
        next = { ...prev, classes: prev.classes.map(c => c.id === classId ? { ...c, items: c.items.map(i => i.id === id ? { ...i, trigger: value } : i) } : c) }
      } else {
        next = { ...prev, [activeTab]: prev[activeTab].map(i => i.id === id ? { ...i, trigger: value } : i) }
      }
      saveDebounced(next); return next
    })
  }

  const updateVoiceTrigger = (id, value) => {
    setConfig(prev => {
      const voiceItem = prev.voice.find(i => i.id === id)
      let next = { ...prev, voice: prev.voice.map(i => i.id === id ? { ...i, trigger: value } : i) }
      if (voiceItem?.classId) next = { ...next, classes: next.classes.map(c => c.id === voiceItem.classId ? { ...c, trigger: value } : c) }
      saveDebounced(next); return next
    })
  }

  // ── Learning actions ──────────────────────────────────────────────────────
  const handleSaveLearned = async (phrase, type, data, label) => {
    await callApi('save_learned_command', phrase, type, data, label)
    const cfg = await callApi('get_config')
    setConfig({ ...DEFAULT_CONFIG, ...(cfg || {}) })
  }

  const handleDeleteLearned = async (id) => {
    await callApi('delete_learned_command', id)
    setConfig(prev => ({ ...prev, learned_commands: prev.learned_commands.filter(c => c.id !== id) }))
    addLog('Удалена выученная команда', 'warning')
  }

  const handleUpdateLearned = async (id) => {
    await callApi('update_learned_command', id, editPhrase, editPhrase)
    setConfig(prev => ({ ...prev, learned_commands: prev.learned_commands.map(c => c.id === id ? { ...c, phrase: editPhrase } : c) }))
    setEditingId(null); setEditPhrase('')
    addLog(`Обновлена команда: "${editPhrase}"`, 'info')
  }

  // ── Derived ───────────────────────────────────────────────────────────────
  const currentTabInfo = TABS.find(t => t.id === activeTab)
  const currentItems   = ['classes','logs','learning'].includes(activeTab) ? null : (config[activeTab] || [])
  const learnedCmds    = config.learned_commands || []

  // ── Theme ─────────────────────────────────────────────────────────────────
  const bg   = isDark ? 'bg-slate-950'    : 'bg-[#f0f4f8]'
  const hdr  = isDark ? 'bg-slate-800/80' : 'bg-blue-50/50'
  const bdr  = isDark ? 'border-slate-800': 'border-blue-100'
  const cnt  = isDark ? 'bg-slate-950'    : 'bg-slate-50/30'
  const txt  = isDark ? 'text-slate-100'  : 'text-slate-800'
  const sub  = isDark ? 'text-slate-400'  : 'text-slate-500'
  const card = isDark ? 'bg-slate-800 border-slate-700 hover:border-blue-500' : 'bg-white border-blue-100 hover:border-blue-300'
  const empty= isDark ? 'text-slate-500 border-slate-700 bg-slate-800' : 'text-slate-400 border-slate-200 bg-white'
  const inp  = isDark ? 'bg-slate-900 border-slate-700 text-slate-200' : 'bg-slate-50 border-slate-200'

  if (loading) return <div className={`w-screen h-screen flex items-center justify-center ${bg}`}><div className="flex flex-col items-center gap-3"><div className="w-8 h-8 border-4 border-blue-500 border-t-transparent rounded-full animate-spin" /><p className="text-slate-400 text-sm">Загрузка...</p></div></div>
  if (error)   return <div className={`w-screen h-screen flex items-center justify-center ${bg}`}><p className="text-red-500 font-medium">{error}</p></div>

  return (
    <div className={`w-screen h-screen flex flex-col font-sans ${bg} ${txt} overflow-hidden`}>

      {/* Unrecognized modal */}
      {unrecognizedModal && (
        <UnrecognizedModal
          phrase={unrecognizedModal.phrase}
          options={unrecognizedModal.options}
          dark={isDark}
          onSave={handleSaveLearned}
          onDismiss={() => setUnrecognizedModal(null)}
        />
      )}

      {/* Header */}
      <div className={`${hdr} ${bdr} border-b px-6 py-4 flex items-center justify-between flex-shrink-0`}>
        <div className="flex items-center gap-3">
          <div className="bg-blue-500 p-2 rounded-lg shadow-sm"><Settings className="w-5 h-5 text-white" /></div>
          <div>
            <h1 className={`text-lg font-semibold ${txt}`}>Kotak</h1>
            <p className={`text-xs ${sub}`}>Win+0 закрывает все · автосохранение</p>
          </div>
        </div>
        <div className="flex items-center gap-2">
          <button onClick={() => setIsDark(v => !v)} className={`p-2 rounded-lg border shadow-sm transition-colors ${isDark ? 'text-slate-400 bg-slate-800 border-slate-700 hover:bg-slate-700' : 'text-slate-500 bg-white border-slate-200 hover:bg-slate-100'}`}>{isDark ? <Sun className="w-4 h-4" /> : <Moon className="w-4 h-4" />}</button>
          <button onClick={() => setShowJson(v => !v)} className={`flex items-center gap-2 px-3 py-2 text-sm font-medium rounded-lg transition-colors ${isDark ? 'text-blue-400 bg-blue-900/30 hover:bg-blue-900/50' : 'text-blue-600 bg-blue-100/50 hover:bg-blue-100'}`}><FileJson className="w-4 h-4" />JSON</button>
        </div>
      </div>

      {/* Tabs */}
      <div className={`${isDark ? 'bg-slate-900' : 'bg-white'} ${bdr} border-b flex px-6 pt-3 gap-1 flex-shrink-0`}>
        {TABS.map(tab => {
          const Icon = tab.icon; const isActive = activeTab === tab.id
          return (
            <button key={tab.id} onClick={() => setActiveTab(tab.id)}
              className={`flex items-center gap-2 px-4 py-2.5 rounded-t-xl font-medium transition-all duration-200 border-b-2 text-sm ${isActive ? (isDark ? 'bg-blue-900/20 border-blue-500 text-blue-400' : 'bg-blue-50 border-blue-500 text-blue-700') : (isDark ? 'border-transparent text-slate-400 hover:text-slate-200 hover:bg-slate-800/50' : 'border-transparent text-slate-500 hover:text-slate-700 hover:bg-slate-50')}`}>
              <Icon className={`w-4 h-4 ${isActive ? 'text-blue-500' : isDark ? 'text-slate-500' : 'text-slate-400'}`} />
              {tab.label}
              {tab.id === 'learning' && learnedCmds.length > 0 && <span className="ml-1 text-xs bg-yellow-500/20 text-yellow-400 px-1.5 py-0.5 rounded-full">{learnedCmds.length}</span>}
              {tab.id === 'logs' && logs.length > 0 && <span className="ml-1 text-xs bg-blue-500/20 text-blue-400 px-1.5 py-0.5 rounded-full">{logs.length}</span>}
            </button>
          )
        })}
      </div>

      {/* Content */}
      <div className={`flex-1 overflow-y-auto p-6 ${cnt} flex flex-col gap-4`}>

        {/* ── ANALYTICS TAB ── */}
        {activeTab === 'analytics' && (
          <>
            <div className="flex justify-between items-center">
              <div>
                <h2 className={`text-base font-medium ${txt}`}>Аналитика</h2>
                <p className={`text-xs mt-0.5 ${sub}`}>Статистика использования и ошибки распознавания</p>
              </div>
              <button onClick={async () => { await callApi('clear_analytics'); setAnalytics(null) }}
                className={`flex items-center gap-1.5 text-sm border px-3 py-1.5 rounded-lg font-medium transition-colors ${isDark ? 'bg-slate-900 border-red-800 text-red-400 hover:bg-red-900/30' : 'bg-white border-red-200 text-red-600 hover:bg-red-50'}`}>
                <Trash2 className="w-3.5 h-3.5" /> Сбросить
              </button>
            </div>

            {!analytics ? (
              <div className={`flex flex-col items-center justify-center py-16 border-2 border-dashed rounded-xl ${empty}`}>
                <BarChart3 className={`w-12 h-12 mb-3 ${isDark ? 'text-slate-600' : 'text-slate-300'}`} />
                <p className="text-sm font-medium mb-1">Нет данных</p>
                <p className={`text-xs ${isDark ? 'text-slate-600' : 'text-slate-400'}`}>Начните пользоваться — статистика появится</p>
              </div>
            ) : (
              <>
                {/* Summary cards */}
                <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
                  {[
                    { label: 'Команд сегодня', value: analytics.today_commands, icon: Mic, color: 'text-blue-400' },
                    { label: 'Ошибок сегодня', value: analytics.today_errors, icon: AlertTriangle, color: 'text-yellow-400' },
                    { label: 'Всего команд', value: analytics.total_commands, icon: Command, color: 'text-green-400' },
                    { label: 'Wake-word', value: analytics.wake_detections, icon: TrendingUp, color: 'text-purple-400' },
                  ].map(card => (
                    <div key={card.label} className={`border rounded-xl p-4 ${isDark ? 'bg-slate-800 border-slate-700' : 'bg-white border-slate-200'}`}>
                      <div className="flex items-center gap-2 mb-2">
                        <card.icon className={`w-4 h-4 ${card.color}`} />
                        <span className={`text-xs ${sub}`}>{card.label}</span>
                      </div>
                      <p className={`text-2xl font-bold ${txt}`}>{card.value}</p>
                    </div>
                  ))}
                </div>

                {/* 7-day chart (simple bars) */}
                <div className={`border rounded-xl p-4 ${isDark ? 'bg-slate-800 border-slate-700' : 'bg-white border-slate-200'}`}>
                  <h3 className={`text-sm font-medium mb-3 ${txt}`}>Последние 7 дней</h3>
                  <div className="flex items-end gap-2 h-32">
                    {(analytics.last_7_days || []).map(day => {
                      const maxVal = Math.max(...(analytics.last_7_days || []).map(d => d.commands + d.errors), 1)
                      const cmdH = Math.max(4, (day.commands / maxVal) * 100)
                      const errH = Math.max(0, (day.errors / maxVal) * 100)
                      const isToday = day.date === new Date().toISOString().slice(0, 10)
                      return (
                        <div key={day.date} className="flex-1 flex flex-col items-center gap-1">
                          <div className="w-full flex flex-col items-center" style={{height: '100px'}}>
                            <div className="flex-1" />
                            <div className="w-full flex flex-col justify-end" style={{height: `${cmdH}%`, minHeight: '4px'}}>
                              <div className={`w-full rounded-t ${isDark ? 'bg-blue-500/60' : 'bg-blue-400'}`} style={{height: '100%'}} />
                            </div>
                            <div className="w-full" style={{height: `${errH}%`, minHeight: errH ? '2px' : '0'}}>
                              <div className={`w-full rounded-b ${isDark ? 'bg-yellow-500/60' : 'bg-yellow-400'}`} style={{height: '100%'}} />
                            </div>
                          </div>
                          <span className={`text-[10px] ${isToday ? (isDark ? 'text-blue-400 font-bold' : 'text-blue-600 font-bold') : sub}`}>
                            {day.date.slice(5)}
                          </span>
                        </div>
                      )
                    })}
                  </div>
                  <div className="flex gap-4 mt-2">
                    <span className="flex items-center gap-1 text-xs text-blue-400">■ Команды</span>
                    <span className="flex items-center gap-1 text-xs text-yellow-400">■ Ошибки</span>
                  </div>
                </div>

                {/* Top commands */}
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                  <div className={`border rounded-xl p-4 ${isDark ? 'bg-slate-800 border-slate-700' : 'bg-white border-slate-200'}`}>
                    <h3 className={`text-sm font-medium mb-3 flex items-center gap-2 ${txt}`}>
                      <TrendingUp className="w-4 h-4 text-blue-400" /> Топ команд
                    </h3>
                    {(analytics.top_commands || []).length === 0 ? (
                      <p className={`text-xs ${sub}`}>Пока нет данных</p>
                    ) : (
                      <div className="flex flex-col gap-2">
                        {(analytics.top_commands || []).map(([phrase, count], i) => (
                          <div key={i} className="flex items-center gap-2">
                            <span className={`text-xs font-mono px-1.5 py-0.5 rounded ${isDark ? 'bg-slate-900 text-blue-300' : 'bg-slate-100 text-blue-600'}`}>{phrase}</span>
                            <span className={`text-xs ${sub}`}>{count} раз</span>
                            <div className="flex-1" />
                            <div className={`h-1.5 rounded-full ${isDark ? 'bg-blue-500/40' : 'bg-blue-300'}`} style={{width: `${Math.min(100, (count / analytics.top_commands[0][1]) * 100)}%`}} />
                          </div>
                        ))}
                      </div>
                    )}
                  </div>

                  <div className={`border rounded-xl p-4 ${isDark ? 'bg-slate-800 border-slate-700' : 'bg-white border-slate-200'}`}>
                    <h3 className={`text-sm font-medium mb-3 flex items-center gap-2 ${txt}`}>
                      <AlertTriangle className="w-4 h-4 text-yellow-400" /> Частые ошибки
                    </h3>
                    {(analytics.top_errors || []).length === 0 ? (
                      <p className={`text-xs text-green-400`}>Ошибок нет!</p>
                    ) : (
                      <div className="flex flex-col gap-2">
                        {(analytics.top_errors || []).map(([phrase, count], i) => (
                          <div key={i} className="flex items-center gap-2">
                            <span className={`text-xs font-mono px-1.5 py-0.5 rounded ${isDark ? 'bg-slate-900 text-yellow-300' : 'bg-slate-100 text-yellow-600'}`}>{phrase}</span>
                            <span className={`text-xs ${sub}`}>{count} раз</span>
                            <div className="flex-1" />
                            <div className={`h-1.5 rounded-full ${isDark ? 'bg-yellow-500/40' : 'bg-yellow-300'}`} style={{width: `${Math.min(100, (count / analytics.top_errors[0][1]) * 100)}%`}} />
                          </div>
                        ))}
                      </div>
                    )}
                  </div>
                </div>

                {/* Suggestions */}
                {(analytics.suggestions || []).length > 0 && (
                  <div className={`border rounded-xl p-4 ${isDark ? 'bg-slate-800 border-yellow-500/20 border-l-4 border-l-yellow-500' : 'bg-white border-yellow-200 border-l-4 border-l-yellow-500'}`}>
                    <h3 className={`text-sm font-medium mb-3 flex items-center gap-2 ${txt}`}>
                      <Lightbulb className="w-4 h-4 text-yellow-400" /> Подсказки
                    </h3>
                    <div className="flex flex-col gap-2">
                      {(analytics.suggestions || []).map((s, i) => (
                        <div key={i} className={`text-xs p-2 rounded-lg ${isDark ? 'bg-slate-900 text-slate-300' : 'bg-slate-50 text-slate-600'}`}>
                          {s.reason}
                        </div>
                      ))}
                    </div>
                  </div>
                )}
              </>
            )}
          </>
        )}

        {/* ── LEARNING TAB ── */}
        {activeTab === 'learning' && (
          <>
            <div className="flex justify-between items-center">
              <div>
                <h2 className={`text-base font-medium ${txt}`}>Выученные команды</h2>
                <p className={`text-xs mt-0.5 ${sub}`}>Скажи неизвестную команду — появится окно привязки</p>
              </div>
            </div>

            {learnedCmds.length === 0 ? (
              <div className={`flex flex-col items-center justify-center py-16 border-2 border-dashed rounded-xl ${empty}`}>
                <Brain className={`w-12 h-12 mb-3 ${isDark ? 'text-slate-600' : 'text-slate-300'}`} />
                <p className="text-sm font-medium mb-1">Нет выученных команд</p>
                <p className={`text-xs text-center max-w-xs ${isDark ? 'text-slate-600' : 'text-slate-400'}`}>
                  Скажи wake-word и любую фразу которой нет в настройках — появится окно с вопросом что запустить
                </p>
              </div>
            ) : (
              <div className="flex flex-col gap-3">
                {learnedCmds.map(cmd => (
                  <div key={cmd.id} className={`border rounded-xl p-4 shadow-sm transition-colors ${card}`}>
                    <div className="flex items-start gap-3">
                      <div className="flex-1 min-w-0">
                        {editingId === cmd.id ? (
                          <div className="flex gap-2 mb-2">
                            <input type="text" value={editPhrase} onChange={e => setEditPhrase(e.target.value)}
                              onKeyDown={e => e.key === 'Enter' && handleUpdateLearned(cmd.id)}
                              className={`flex-1 border rounded-lg px-3 py-1.5 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500/50 ${inp}`}
                              autoFocus
                            />
                            <button onClick={() => handleUpdateLearned(cmd.id)} className="bg-green-500 hover:bg-green-600 text-white px-3 py-1.5 rounded-lg text-sm font-medium"><Check className="w-4 h-4" /></button>
                            <button onClick={() => { setEditingId(null); setEditPhrase('') }} className={`px-3 py-1.5 rounded-lg text-sm ${isDark ? 'text-slate-400 hover:bg-slate-700' : 'text-slate-400 hover:bg-slate-100'}`}><X className="w-4 h-4" /></button>
                          </div>
                        ) : (
                          <div className="flex items-center gap-2 mb-1">
                            <span className="font-mono text-yellow-300 font-medium text-sm">"{cmd.phrase}"</span>
                            <button onClick={() => { setEditingId(cmd.id); setEditPhrase(cmd.phrase) }} className={`p-1 rounded transition-colors ${isDark ? 'text-slate-500 hover:text-slate-300' : 'text-slate-400 hover:text-slate-600'}`}><Edit2 className="w-3 h-3" /></button>
                          </div>
                        )}
                        <div className="flex items-center gap-2 flex-wrap">
                          <span className={`text-xs px-2 py-0.5 rounded-full font-medium ${
                            cmd.action_type === 'launch' ? 'bg-blue-500/20 text-blue-400' :
                            cmd.action_type === 'macro'  ? 'bg-purple-500/20 text-purple-400' :
                            'bg-green-500/20 text-green-400'
                          }`}>{cmd.action_type}</span>
                          <span className={`text-xs ${sub}`}>{cmd.action_label}</span>
                          {cmd.uses > 0 && <span className={`text-xs ${isDark ? 'text-slate-600' : 'text-slate-400'}`}>· использована {cmd.uses} раз</span>}
                          {cmd.created_at && <span className={`text-xs ${isDark ? 'text-slate-600' : 'text-slate-400'}`}>· {new Date(cmd.created_at).toLocaleDateString('ru')}</span>}
                        </div>
                      </div>
                      <button onClick={() => handleDeleteLearned(cmd.id)} className={`p-2 rounded-lg transition-colors flex-shrink-0 ${isDark ? 'text-slate-500 hover:text-red-400 hover:bg-red-900/20' : 'text-slate-400 hover:text-red-500 hover:bg-red-50'}`}><Trash2 className="w-4 h-4" /></button>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </>
        )}

        {/* ── LOGS TAB ── */}
        {activeTab === 'logs' && (
          <div className="flex flex-col bg-[#0b1120] rounded-xl overflow-hidden shadow-inner border border-slate-700/50" style={{minHeight:'400px'}}>
            <div className="bg-slate-800/80 px-4 py-3 border-b border-slate-700/80 flex justify-between items-center flex-shrink-0">
              <div className="flex items-center gap-2">
                <Terminal className="w-5 h-5 text-green-400" />
                <span className="font-semibold text-slate-200">Системный журнал</span>
                <span className="text-xs text-slate-500 ml-2">{logs.length} записей</span>
              </div>
              <button onClick={() => setLogs([])} className="text-xs font-medium text-slate-400 hover:text-white transition-colors px-3 py-1.5 bg-slate-700/50 hover:bg-slate-600 rounded-lg">Очистить</button>
            </div>
            <div className="flex-1 overflow-y-auto p-4 flex flex-col gap-1 font-mono text-[13px]">
              {logs.length === 0 ? <div className="flex items-center justify-center h-32 text-slate-600 italic">Журнал пуст...</div>
              : logs.map(log => (
                <div key={log.id} className="flex gap-3 hover:bg-slate-800/40 px-3 py-1.5 rounded-lg transition-colors">
                  <span className="text-slate-500 whitespace-nowrap flex-shrink-0">[{log.time}]</span>
                  <span className={log.type==='error'?'text-red-400':log.type==='success'?'text-green-400':log.type==='warning'?'text-yellow-400':'text-blue-300'}>{log.message}</span>
                </div>
              ))}
            </div>
          </div>
        )}

        {/* ── CLASSES TAB ── */}
        {activeTab === 'classes' && (<>
          <div className="flex justify-between items-center">
            <h2 className={`text-base font-medium ${sub}`}>Классы ({config.classes.length})</h2>
            {!isCreatingClass && <button onClick={() => setIsCreatingClass(true)} className="flex items-center gap-2 bg-blue-500 hover:bg-blue-600 text-white px-4 py-2 rounded-lg font-medium text-sm shadow-sm transition-all active:scale-95"><Plus className="w-4 h-4" /> Создать класс</button>}
          </div>
          {isCreatingClass && (
            <div className={`border-2 rounded-xl p-4 flex flex-col gap-3 shadow-sm ${isDark ? 'bg-slate-800 border-slate-600' : 'bg-white border-blue-200'}`}>
              <input type="text" value={newClassName} autoFocus onChange={e => setNewClassName(e.target.value)} onKeyDown={e => e.key === 'Enter' && handleCreateClass()} placeholder="Имя класса" className={`w-full border rounded-lg px-4 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500/50 ${inp}`} />
              <div className="relative"><div className="absolute inset-y-0 left-0 pl-3 flex items-center pointer-events-none"><Mic className="w-4 h-4 text-slate-400" /></div><input type="text" value={newClassTrigger} onChange={e => setNewClassTrigger(e.target.value)} placeholder="Голосовая команда для класса" className={`w-full pl-9 border rounded-lg px-4 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500/50 ${inp}`} /></div>
              <div className="flex gap-2">
                <button onClick={handleCreateClass} className="bg-green-500 hover:bg-green-600 text-white px-4 py-2 rounded-lg font-medium text-sm transition-colors">Сохранить</button>
                <button onClick={() => { setIsCreatingClass(false); setNewClassName(''); setNewClassTrigger('') }} className={`p-2 rounded-lg transition-colors ${isDark ? 'text-slate-400 hover:bg-slate-700' : 'text-slate-400 hover:bg-slate-100'}`}><X className="w-5 h-5" /></button>
              </div>
            </div>
          )}
          <div className="flex flex-col gap-4">
            {config.classes.length === 0 && !isCreatingClass ? (
              <div className={`flex flex-col items-center justify-center py-12 border-2 border-dashed rounded-xl ${empty}`}><Layers className={`w-10 h-10 mb-3 ${isDark?'text-slate-600':'text-slate-300'}`} /><p className="text-sm">Нет классов.</p></div>
            ) : config.classes.map(cls => (
              <div key={cls.id} className={`border rounded-xl overflow-hidden shadow-sm ${isDark?'bg-slate-800 border-slate-700':'bg-white border-slate-200'}`}>
                <div className={`px-5 py-3 border-b flex justify-between items-center ${isDark?'bg-slate-800/80 border-slate-700':'bg-slate-50 border-slate-200'}`}>
                  <div><h3 className={`font-semibold ${isDark?'text-slate-200':'text-slate-700'}`}>{cls.name}</h3>{cls.trigger && <p className="text-xs text-slate-400 mt-0.5">🎤 {cls.trigger}</p>}</div>
                  <div className="flex items-center gap-2">
                    <button onClick={() => handleAddClick(cls.id)} className={`flex items-center gap-1.5 text-sm border px-3 py-1.5 rounded-lg font-medium transition-colors ${isDark?'bg-slate-900 border-blue-800 text-blue-400 hover:bg-blue-900/30':'bg-white border-blue-200 text-blue-600 hover:bg-blue-50'}`}><Plus className="w-4 h-4" /> Добавить</button>
                    <button onClick={() => removeClass(cls.id)} className={`p-1.5 rounded-lg transition-colors ${isDark?'text-slate-500 hover:text-red-400 hover:bg-red-900/20':'text-slate-400 hover:text-red-500 hover:bg-red-50'}`}><Trash2 className="w-4 h-4" /></button>
                  </div>
                </div>
                <div className={`p-4 flex flex-col gap-3 ${isDark?'bg-slate-900/30':'bg-slate-50/50'}`}>
                  {cls.items.length === 0 ? <p className={`text-sm text-center py-4 ${isDark?'text-slate-500':'text-slate-400'}`}>Пока нет программ.</p>
                  : cls.items.map(item => (
                    <div key={item.id} className={`border rounded-xl p-3 shadow-sm transition-colors flex flex-col sm:flex-row gap-3 items-start sm:items-center ${card}`}>
                      <div className="flex-1 min-w-0"><h4 className={`font-medium text-sm mb-0.5 truncate ${isDark?'text-slate-100':'text-slate-800'}`}>{item.name}</h4><p className={`text-xs font-mono p-1 rounded border truncate ${isDark?'text-slate-500 bg-slate-900 border-slate-700/50':'text-slate-400 bg-slate-50 border-slate-100'}`} title={item.path}>{item.path}</p></div>
                      <div className="w-full sm:w-56"><HotkeyInput value={item.trigger} onChange={val => updateTrigger(item.id, val, cls.id)} type="hotkey" dark={isDark} /></div>
                      <button onClick={() => removeItem(item.id, cls.id)} className={`p-2 rounded-lg transition-colors ml-auto sm:ml-0 ${isDark?'text-slate-500 hover:text-red-400 hover:bg-red-900/20':'text-slate-400 hover:text-red-500 hover:bg-red-50'}`}><Trash2 className="w-4 h-4" /></button>
                    </div>
                  ))}
                </div>
              </div>
            ))}
          </div>
        </>)}

        {/* ── VOICE TAB ── */}
        {activeTab === 'voice' && (<>
          <div className="flex justify-between items-center">
            <h2 className={`text-base font-medium ${sub}`}>Список программ ({currentItems.length})</h2>
            <button onClick={() => handleAddClick(null)} className="flex items-center gap-2 bg-blue-500 hover:bg-blue-600 text-white px-4 py-2 rounded-lg font-medium text-sm shadow-sm transition-all active:scale-95"><Plus className="w-4 h-4" /> Добавить</button>
          </div>
          <div className="flex flex-col gap-3">
            {currentItems.length === 0 ? <div className={`flex flex-col items-center justify-center py-16 border-2 border-dashed rounded-xl ${empty}`}><FolderOpen className={`w-10 h-10 mb-3 ${isDark?'text-slate-600':'text-slate-300'}`} /><p className="text-sm">Список пуст.</p></div>
            : currentItems.map(item => (
              <div key={item.id} className={`border rounded-xl p-4 shadow-sm transition-colors flex flex-col sm:flex-row gap-3 items-start sm:items-center ${card} ${item.isClass?'border-l-4 border-l-purple-500':''}`}>
                <div className="flex-1 min-w-0">
                  <div className="flex items-center gap-2 mb-1"><h3 className={`font-semibold text-sm truncate ${isDark?'text-slate-100':'text-slate-800'}`}>{item.name}</h3>{item.isClass && <span className="text-xs bg-purple-900/40 text-purple-400 px-2 py-0.5 rounded-full font-medium flex-shrink-0">Класс</span>}</div>
                  {!item.isClass ? <p className={`text-xs font-mono p-1.5 rounded border truncate ${isDark?'text-slate-500 bg-slate-900 border-slate-700/50':'text-slate-400 bg-slate-50 border-slate-100'}`} title={item.path}>{item.path}</p> : <p className={`text-xs ${sub}`}>Запускает все программы класса</p>}
                </div>
                <div className="w-full sm:w-56"><label className={`block text-xs font-medium mb-1 ${sub}`}>Голосовая команда</label><HotkeyInput value={item.trigger} onChange={val => updateVoiceTrigger(item.id, val)} type="voice" dark={isDark} /></div>
                {!item.isClass && <button onClick={() => removeItem(item.id)} className={`p-2 rounded-lg transition-colors ml-auto sm:ml-0 flex-shrink-0 ${isDark?'text-slate-500 hover:text-red-400 hover:bg-red-900/20':'text-slate-400 hover:text-red-500 hover:bg-red-50'}`}><Trash2 className="w-4 h-4" /></button>}
              </div>
            ))}
          </div>
        </>)}

        {/* ── HOTKEYS / WHITELIST ── */}
        {(activeTab === 'hotkeys' || activeTab === 'whitelist') && (<>
          <div className="flex justify-between items-center">
            <h2 className={`text-base font-medium ${sub}`}>Список программ ({currentItems?.length || 0})</h2>
            <button onClick={() => handleAddClick(null)} className="flex items-center gap-2 bg-blue-500 hover:bg-blue-600 text-white px-4 py-2 rounded-lg font-medium text-sm shadow-sm transition-all active:scale-95"><Plus className="w-4 h-4" /> Добавить</button>
          </div>
          <div className="flex flex-col gap-3">
            {!currentItems || currentItems.length === 0 ? <div className={`flex flex-col items-center justify-center py-16 border-2 border-dashed rounded-xl ${empty}`}><FolderOpen className={`w-10 h-10 mb-3 ${isDark?'text-slate-600':'text-slate-300'}`} /><p className="text-sm">Список пуст. Нажмите «Добавить».</p></div>
            : currentItems.map(item => (
              <div key={item.id} className={`border rounded-xl p-4 shadow-sm transition-colors flex flex-col sm:flex-row gap-3 items-start sm:items-center ${card}`}>
                <div className="flex-1 min-w-0"><h3 className={`font-semibold text-sm mb-1 truncate ${isDark?'text-slate-100':'text-slate-800'}`}>{item.name}</h3><p className={`text-xs font-mono p-1.5 rounded border truncate ${isDark?'text-slate-500 bg-slate-900 border-slate-700/50':'text-slate-400 bg-slate-50 border-slate-100'}`} title={item.path}>{item.path}</p></div>
                {currentTabInfo?.triggerLabel && <div className="w-full sm:w-56"><label className={`block text-xs font-medium mb-1 ${sub}`}>{currentTabInfo.triggerLabel}</label><HotkeyInput value={item.trigger} onChange={val => updateTrigger(item.id, val)} type={currentTabInfo.triggerType} dark={isDark} /></div>}
                <button onClick={() => removeItem(item.id)} className={`p-2 rounded-lg transition-colors ml-auto sm:ml-0 flex-shrink-0 ${isDark?'text-slate-500 hover:text-red-400 hover:bg-red-900/20':'text-slate-400 hover:text-red-500 hover:bg-red-50'}`}><Trash2 className="w-4 h-4" /></button>
              </div>
            ))}
          </div>
        </>)}
      </div>

      {/* JSON */}
      {showJson && (
        <div className={`border-t p-4 overflow-y-auto flex-shrink-0 h-56 ${isDark?'bg-[#0b1120] border-slate-800':'bg-slate-800 border-slate-200'}`}>
          <span className="text-xs font-mono text-slate-400">config.json</span>
          <pre className="text-xs font-mono text-blue-300 whitespace-pre-wrap mt-2">{JSON.stringify(config, null, 2)}</pre>
        </div>
      )}
    </div>
  )
}
