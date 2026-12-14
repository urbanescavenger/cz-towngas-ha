"""Constants for the Changzhou Towngas (常州港华燃气) integration."""

DOMAIN = "cz_towngas"
NAME = "常州港华燃气"

API_URL = "https://weixin.96077.com/dbg/post"
WECHAT_APPID = "wx425047e2d2a43ca3"

# OAuth redirect goes to a non-SPA path on the registered domain so the SPA
# does not consume the code; the user copies the resulting URL out of WeChat.
OAUTH_URL = (
    "https://open.weixin.qq.com/connect/oauth2/authorize"
    f"?appid={WECHAT_APPID}"
    "&redirect_uri=https%3A%2F%2Fweixin.96077.com%2Foauth_noop"
    "&response_type=code&scope=snsapi_base&state=1#wechat_redirect"
)

CONF_CODE = "code"
CONF_SYSID = "sysid"
CONF_CUSTID = "custid"
CONF_ACCOUNT_NAME = "account_name"
CONF_METER_NO = "meter_no"
CONF_ADDRESS = "address"
CONF_SCAN_INTERVAL_HOURS = "scan_interval_hours"

DEFAULT_SCAN_INTERVAL_HOURS = 6
MIN_SCAN_INTERVAL_HOURS = 1
MAX_SCAN_INTERVAL_HOURS = 24

SERVICE_SYSID = "Comm_QuerySysID"
SERVICE_BIND_USER = "Comm_QueryBindUser"
SERVICE_BILL_LIST = "Comm_QueryGasBillList"
SERVICE_BILL_DETAIL = "Comm_QueryGasBill"
SERVICE_DAILY_GAS = "Comm_QueryDailyGas"
SERVICE_STEP_GAS = "Comm_QueryStepGas"
SERVICE_ARREARS = "Comm_QueryArrears"
