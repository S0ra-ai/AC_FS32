<template>
  <view
    class="base-icon"
    :style="iconStyle"
    :role="title ? 'img' : undefined"
    :aria-label="title || undefined"
    :aria-hidden="computedAriaHidden"
  >
    <component
      :is="IconComponent"
      :size="normalizedSize"
      :stroke-width="strokeWidth"
      :color="color"
      aria-hidden="true"
    />
  </view>
</template>

<script setup lang="ts">
import { computed, type Component } from 'vue'
import {
  Activity,
  AlertTriangle,
  Battery,
  Bot,
  Calendar,
  Camera,
  Car,
  ChartColumn,
  ChartLine,
  Check,
  ChevronDown,
  ChevronRight,
  CircleHelp,
  ClipboardList,
  Dog,
  Dumbbell,
  Flame,
  FlaskConical,
  Gamepad2,
  GraduationCap,
  Heart,
  Home,
  Info,
  ListChecks,
  Map,
  MapPin,
  Medal,
  MessageCircle,
  Mic,
  Navigation,
  Pause,
  PenLine,
  Pin,
  PinOff,
  Play,
  RefreshCw,
  Route,
  School,
  Search,
  Send,
  Settings,
  Shield,
  Siren,
  Smartphone,
  Square,
  Target,
  Trash2,
  TrendingUp,
  Trophy,
  UserCheck,
  UserRound,
  Users,
  Video,
  Volume2,
  Wifi,
  X,
  Zap,
} from 'lucide-vue-next'

const iconMap = {
  home: Home,
  device: Smartphone,
  map: Map,
  message: MessageCircle,
  settings: Settings,
  alert: AlertTriangle,
  battery: Battery,
  wifi: Wifi,
  activity: Activity,
  play: Play,
  pause: Pause,
  stop: Square,
  mic: Mic,
  volume: Volume2,
  camera: Camera,
  navigation: Navigation,
  shield: Shield,
  refresh: RefreshCw,
  check: Check,
  x: X,
  chevron: ChevronRight,
  'chevron-down': ChevronDown,
  'map-pin': MapPin,
  pin: Pin,
  'pin-off': PinOff,
  trash: Trash2,
  heart: Heart,
  gamepad: Gamepad2,
  car: Car,
  test: FlaskConical,
  dog: Dog,
  robot: Bot,
  trophy: Trophy,
  medal: Medal,
  flame: Flame,
  dumbbell: Dumbbell,
  'trending-up': TrendingUp,
  chart: ChartColumn,
  'chart-line': ChartLine,
  target: Target,
  users: Users,
  user: UserRound,
  'user-check': UserCheck,
  teacher: GraduationCap,
  school: School,
  clipboard: ClipboardList,
  'list-checks': ListChecks,
  file: PenLine,
  calendar: Calendar,
  search: Search,
  video: Video,
  info: Info,
  send: Send,
  zap: Zap,
  route: Route,
  siren: Siren,
} satisfies Record<string, Component>

type IconName = keyof typeof iconMap

const props = withDefaults(defineProps<{
  name: IconName | string
  size?: number | string
  strokeWidth?: number | string
  color?: string
  title?: string
  ariaHidden?: boolean
}>(), {
  size: 24,
  strokeWidth: 2,
  color: 'currentColor',
  title: '',
  ariaHidden: undefined,
})

const IconComponent = computed(() => iconMap[props.name as IconName] ?? CircleHelp)
const normalizedSize = computed(() => {
  if (typeof props.size === 'number') return props.size
  const parsed = Number.parseFloat(props.size)
  return Number.isFinite(parsed) ? parsed : 24
})
const computedAriaHidden = computed(() => props.ariaHidden ?? !props.title)
const iconStyle = computed(() => ({
  color: props.color,
  width: typeof props.size === 'number' ? `${props.size}px` : props.size,
  height: typeof props.size === 'number' ? `${props.size}px` : props.size,
}))
</script>

<style scoped>
.base-icon {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
  line-height: 0;
  vertical-align: middle;
}

.base-icon :deep(svg) {
  display: block;
  width: 100%;
  height: 100%;
}
</style>
