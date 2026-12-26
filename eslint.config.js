// ESLint for RetroDB's own browser JavaScript (static/js/).
// Third-party code and the built bundles are not ours to lint.
import js from "@eslint/js";
import globals from "globals";

// Page-wide names one script defines and others use. The scripts are plain
// <script> files sharing one page scope, so ESLint cannot see across them.
// A new shared name goes here, under the file that defines it.
const shared = {
  // static/js/apply-progress.js
  ApplyProgress: "readonly",
  // static/js/all-games-controller.js
  AllGamesController: "readonly",
  exitBulkMode: "readonly",
  toggleBulkMode: "readonly",
  // static/js/box-viewer.js
  BoxViewer: "readonly",
  // static/js/bulk-edit.js
  BulkEditController: "readonly",
  // static/js/bulk-scrape-outcomes.js
  BulkScrapeOutcomes: "readonly",
  // static/js/bulk-scrape.js
  BulkScrapeController: "readonly",
  // static/js/filters.js
  AlphabetNav: "readonly",
  // static/js/game-list.js
  BackToTopController: "readonly",
  FanartController: "readonly",
  RetroDB: "readonly",
  // static/js/game-modals.js
  HLTBManager: "readonly",
  TagPicker: "readonly",
  initDateMask: "readonly",
  openGameDetailModal: "readonly",
  sortTitleFor: "readonly",
  // static/js/hardware-model.js
  HardwareModel: "readonly",
  // static/js/main.js
  syncScreenshotModal: "readonly",
  // static/js/toast-controller.js
  ToastController: "readonly",
  UnifiedToastController: "readonly",
  getThemedIcon: "readonly",
  // static/js/utils.js
  API: "readonly",
  DOM: "readonly",
  ModalFocusTrap: "readonly",
  Notifications: "readonly",
  StickyScroll: "readonly",
  actionArgs: "readonly",
  createJobPoller: "readonly",
  createLatestGuard: "readonly",
  debounce: "readonly",
  escapeHtml: "readonly",
  failMessage: "readonly",
  readJsonReply: "readonly",
  markChosen: "readonly",
  formatBytes: "readonly",
  formatHltbPlaytime: "readonly",
  playTimeSourceHtml: "readonly",
  playTimeSourceText: "readonly",
  playTimeText: "readonly",
  playTimeValue: "readonly",
  formatNumber: "readonly",
  initNavScrollSpy: "readonly",
  safeParseJSON: "readonly",
  setButtonBusy: "readonly",
  saveOnce: "readonly",
  scrollMotion: "readonly",
  scrollToSection: "readonly",
  showLoadFailure: "readonly",
  showNotification: "readonly",
  t: "readonly",
  tField: "readonly",
  tn: "readonly",
  throttle: "readonly",
  // templates/base.html
  showConfirm: "readonly",
  showModal: "readonly",
  // templates/game_detail.html
  GAME_PAGE: "readonly",
  // static/js/game-detail.js
  openEditModal: "readonly",
  openScrapeModal: "readonly",
};

export default [
  { ignores: ["static/js/vendor/**", "static/js/*.bundle.js", "**/*.min.js", "node_modules/**", "dist/**", "build/**"] },
  {
    files: ["static/js/**/*.js"],
    ...js.configs.recommended,
    languageOptions: {
      ecmaVersion: "latest",
      sourceType: "script",
      globals: { ...globals.browser, ...shared },
    },
    rules: {
      ...js.configs.recommended.rules,
      // The defining file declares each shared name; that is not a redeclaration.
      "no-redeclare": ["error", { builtinGlobals: false }],
      // Top-level functions are page globals that templates call from
      // onclick="..." attributes, which ESLint cannot see. Unused names
      // inside functions are still reported; a "_" prefix marks one on purpose.
      "no-unused-vars": ["error", { vars: "local", argsIgnorePattern: "^_", caughtErrors: "none" }],
    },
  },
];
