import { defineStore } from 'pinia'
import { ref } from 'vue'

export const useProfileStore = defineStore('profile', () => {
  const profile = ref({
    knowledge_base: { level: '未知', known_concepts: [], unknown_concepts: [], score_map: {} },
    learning_style: { type: '未知', preferred_formats: [], avg_reading_time_ratio: 0.5 },
    error_patterns: { common_mistakes: [], error_prone_topics: [] },
    cognitive_level: { remember: 0, understand: 0, apply: 0, analyze: 0, evaluate: 0, create: 0 },
    interest_tendency: { directions: [], engagement_topics: [], skip_topics: [] },
    learning_pace: { avg_session_minutes: 0, completion_speed: '未知', peak_hours: [], streak_days: 0 },
    learning_goal: { primary: '', secondary: '', timeline: '', target_projects: [] },
  })

  const lastUpdated = ref('')
  const confidence = ref(0)

  function updateProfile(data) {
    if (data.profile) {
      profile.value = data.profile
    }
    if (data.last_updated) lastUpdated.value = data.last_updated
    if (data.confidence) confidence.value = data.confidence
  }

  function applySSEUpdate(dimension, field, value) {
    const dimMap = {
      knowledge_base: 'knowledge_base',
      learning_style: 'learning_style',
      error_patterns: 'error_patterns',
      cognitive_level: 'cognitive_level',
      interest_tendency: 'interest_tendency',
      learning_pace: 'learning_pace',
      learning_goal: 'learning_goal',
    }
    const key = dimMap[dimension]
    if (key && profile.value[key]) {
      if (Array.isArray(profile.value[key][field])) {
        if (!profile.value[key][field].includes(value)) {
          profile.value[key][field].push(value)
        }
      } else {
        profile.value[key][field] = value
      }
    }
  }

  return {
    profile,
    lastUpdated,
    confidence,
    updateProfile,
    applySSEUpdate,
  }
})
