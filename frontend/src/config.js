// Central app configuration. Change the site name here only.
export const APP_NAME = 'KrishiNexa'

// Sidebar menu. Add new items here; `href` with "#" scrolls to a section on the home page.
export const MENU_ITEMS = [
  { key: 'sell', labelKey: 'nav.sell', href: '/sell', icon: '🌱' },
  { key: 'auctions', labelKey: 'nav.auctions', href: '/#auctions', icon: '🔨' },
  { key: 'myBids', labelKey: 'nav.myBids', href: '/my-bids', icon: '🧾' },
  { key: 'prices', labelKey: 'nav.prices', href: '/prices', icon: '📈' },
  { key: 'shop', labelKey: 'nav.shop', href: '/shop', icon: '🛒' },
  { key: 'wallet', labelKey: 'nav.wallet', href: '/wallet', icon: '👛' },
  { key: 'rewards', labelKey: 'nav.rewards', href: '/rewards', icon: '🎁' },
]

// Defaults; the live values come from GET /api/config so the server stays the source of truth.
export const DEFAULTS = {
  crops: ['Tomato', 'Onion', 'Potato', 'Rice', 'Wheat', 'Maize', 'Chilli', 'Cotton', 'Sugarcane', 'Groundnut', 'Soybean', 'Banana'],
  quality_grades: ['High Quality', 'Average Quality'],
  min_auction_minutes: 1,
  min_bid_quantity_kg: 1,
  password_min_length: 8,
  max_auction_days: 7,
  max_upload_mb: 5,
  reward_percent: 10,
  product_categories: { seeds: 'Seeds', fertilizers: 'Fertilizers', equipment: 'Equipment' },
  max_order_quantity: 99,
  chat_message_max: 500,
  escrow_release_hours: 48,
  dispute_reasons: ['wrong_quantity', 'poor_quality', 'damaged', 'not_delivered', 'other'],
  dispute_max_photos: 3,
  wallet_max_txn: 1000000,
}

export const ALLOWED_IMAGE_TYPES = ['image/jpeg', 'image/png', 'image/webp']
export const ALL_CROPS_ROW_SIZE = 6
export const POLL_FALLBACK_MS = 4000 // used only if the WebSocket cannot connect
export const NOTIFICATION_POLL_MS = 15000
export const CHAT_POLL_MS = 3000 // open conversation: check for new messages this often
export const CHAT_UNREAD_POLL_MS = 15000 // chat icon badge
export const CROP_EMOJI = {
  Tomato: '🍅', Onion: '🧅', Potato: '🥔', Rice: '🌾', Wheat: '🌾', Maize: '🌽', Chilli: '🌶️',
  Cotton: '☁️', Sugarcane: '🎋', Groundnut: '🥜', Soybean: '🫘', Banana: '🍌',
}
