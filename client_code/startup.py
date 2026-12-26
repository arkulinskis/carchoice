"""The app starts here (anvil.yaml: startup module). One server call to learn who is signed in (Anvil's loading
spinner shows meanwhile), the Privacy & Terms kit, then the page for the address in the browser bar."""
import anvil.server

from . import legal, router, state
from . import session_guard

session_guard.start()  # an expired server session reloads quietly instead of "Session expired, refresh now"

LEGAL_THEME = {"accent": "#1f5f8b"}  # colours for the Privacy & Terms page (match --c-brand in app.css)

legal.setup(LEGAL_THEME)
try:
    state.set_me(anvil.server.call("get_me"))
except anvil.server.AppOfflineError:  # an inspection opened earlier still works without a connection (Pages/Inspect)
    state.set_offline()
if state.me():
    legal.refresh_soon()
from . import lifetime  # one-time unlock: free until the App Secret stripe_secret_key is set
if not state.offline():
    lifetime.handle_return()
router.start()
