from selenium.webdriver.common.by import By


def testid(value: str) -> tuple[str, str]:
    return By.CSS_SELECTOR, f'[data-testid="{value}"]'


class CommonLocators:
    PAGE_TITLE = testid("page-title")
    TOAST_MESSAGE = testid("toast-message")
    TOAST_SUCCESS = testid("toast-success")
    TOAST_ERROR = testid("toast-error")
    NAV_DASHBOARD = testid("nav-dashboard")
    NAV_USERS = testid("nav-usuarios")
    NAV_AUDITS = testid("nav-auditorias")
    LOGOUT = testid("logout-button")


class LoginLocators:
    PAGE = testid("login-page")
    EMAIL = testid("login-email")
    PASSWORD = testid("login-password")
    SUBMIT = testid("login-submit")
    ERROR = testid("login-error-message")


class DashboardLocators:
    EXPORT_BUTTON = testid("dashboard-export-button")
    OPEN_MANUAL_AUDIT = testid("dashboard-open-manual-audit-button")
    FILTER_DATE_RANGE = testid("filter-date-range")
    FILTER_STATION = testid("filter-station")
    FILTER_STATUS = testid("filter-status")
    FILTER_CORRECTION_STATUS = testid("filter-correction-status")
    ITEMS_PER_PAGE = testid("items-per-page")
    TABLE = testid("audit-table")
    ROWS = testid("audit-row")
    EMPTY_STATE = testid("audit-empty-state")
    PAGINATION_SUMMARY = testid("pagination-summary")
    REVIEW_BUTTONS = testid("audit-row-review-button")


class ReviewLocators:
    MODAL = testid("review-modal")
    VIDEO = testid("review-video")
    NO_VIDEO = testid("review-no-video")
    INGREDIENTS = testid("ingredient-toggle")
    COMMENT = testid("review-comment")
    BACK = testid("review-back-button")
    SAVE = testid("review-save-button")


class ExportLocators:
    MODAL = testid("modal-exportar-reporte-excel")
    PREVIEW_TABLE = testid("export-preview-table")
    PREVIEW_ROWS = testid("export-preview-row")
    PRIMARY_BUTTON = testid("export-modal-primary-button")
    SECONDARY_BUTTON = testid("export-modal-secondary-button")
    DOWNLOAD_BUTTON = testid("export-download-button")


class ManualAuditLocators:
    STATION = testid("manual-audit-station")
    AUDIT_TYPE = testid("manual-audit-type")
    DATE = testid("manual-audit-date")
    HOUR = testid("manual-audit-hour")
    RUN = testid("manual-audit-run-button")
    PROCESSING = testid("manual-audit-processing")


class AdminLocators:
    USERS_TABLE = testid("admin-users-table")
    USER_ROWS = testid("admin-user-row")
    AUDITS_TABLE = testid("admin-audits-table")
    AUDIT_ROWS = testid("admin-audit-row")
