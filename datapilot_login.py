import json, time
from urllib.request import Request, urlopen
from urllib.parse import urlencode
from urllib.error import HTTPError
import streamlit as st

CSS = """
[data-testid=stApp],body.preview{background:linear-gradient(125deg,#6236bb12,transparent 50%,#205cc30c),#fafbfd;color:#182443}
[data-testid=stHeader]{background:transparent}
[data-testid=stMainBlockContainer]{max-width:1190px;padding:clamp(4rem,10vh,8rem) 2rem}
.dp-story,.dp-panel,.st-key-dp_account{box-sizing:border-box;border-radius:20px;box-shadow:0 16px 48px #17274310;font-family:"Source Sans 3","Segoe UI",Arial,sans-serif}
.dp-story{padding:clamp(24px,3vw,40px);background:linear-gradient(165deg,#6236BB 0%,#182443 235px,#121E39 100%);color:white}
.dp-brand{display:flex;align-items:center;gap:11px;font-size:22px;font-weight:700}
.dp-mark{display:flex;align-items:end;gap:3px;border:2px solid white;border-radius:6px;padding:5px}
.dp-mark i{width:4px;height:9px;border-radius:1px;background:white}
.dp-mark i:nth-child(2){height:16px}.dp-mark i:last-child{height:12px;background:#6de2cd}
.dp-title{font-weight:750;font-size:clamp(33px,3.15vw,46px);letter-spacing:-1.5px;line-height:1.12;margin:38px 0 16px}
.dp-title span{color:#74e3cf}
.dp-copy{color:#d0daef;font-size:17px;line-height:1.55;max-width:440px}
.dp-demo{background:white;color:#182443;border-radius:14px;padding:19px;margin-top:32px}
.dp-head,.dp-data{display:flex;align-items:center;justify-content:space-between;font-size:14px}
.dp-head small{color:#087C79;font-weight:600;background:#e7f7f4;border-radius:6px;padding:4px 8px}
.dp-metrics{display:grid;grid-template-columns:1fr 1fr 1fr;gap:8px;margin:15px 0 20px}
.dp-metrics div{padding:10px 8px;border-top:2px solid #6236BB;border-radius:8px;background:#f4f0fa;font-size:12px}
.dp-metrics div:nth-child(2){background:#eff5ff;border-color:#205CC3}
.dp-metrics div:last-child{background:#eaf8f6;border-color:#087C79}
.dp-metrics b{display:block;margin-top:4px;font-size:clamp(14px,1.25vw,19px)}
.dp-data{margin-top:10px;gap:14px;font-size:12px;font-variant-numeric:tabular-nums}
.dp-data b{width:48px;text-align:right}
.dp-data div{flex:1;background:#eff2f8;border-radius:4px}
.dp-data i{display:block;height:9px;background:linear-gradient(110deg,#6236BB,#205CC3);border-radius:4px}
.dp-panel,.st-key-dp_account{padding:clamp(22px,3vw,40px);background:#fff;color:#182443;border:1px solid #dce2ee}
.dp-welcome{font-size:31px;font-weight:700;letter-spacing:-.8px}
.dp-muted{font-size:16px;color:#57667d;margin:10px 0 24px}
.st-key-dp_account :is(label,button,p){color:#182443}
.st-key-dp_account [data-baseweb=tab][aria-selected=true] p{color:#087C79}
.st-key-dp_account [data-baseweb=tab-highlight]{background:#087C79}
.st-key-dp_account [data-baseweb=tab-border]{background:#dce3ea}
.st-key-dp_account [data-baseweb=base-input],.st-key-dp_account [data-baseweb=input]{background:#eff5f6;color:#182443;border-radius:10px}
.st-key-dp_account input{color:#182443;-webkit-text-fill-color:#182443;min-height:46px}
.st-key-dp_account input::placeholder{-webkit-text-fill-color:#667387}
.st-key-dp_account button[kind=primaryFormSubmit],.dp-submit{background:linear-gradient(110deg,#6236BB,#205CC3);color:white;border:0;border-radius:10px;min-height:50px}
.st-key-dp_account button[kind=primaryFormSubmit] p{color:white}
@media(max-width:700px){[data-testid=stMainBlockContainer]{padding:4rem 1rem 2rem}.dp-demo{display:none}.dp-title{margin-top:16px}.dp-copy{font-size:15px}}
@media(min-width:701px) and (max-width:930px){.dp-metrics{grid-template-columns:1fr 1fr}.dp-metrics div:last-child{display:none}.dp-demo{padding:12px}}
"""
HERO = """<div class="dp-story">
<div class="dp-brand"><div class="dp-mark"><i></i><i></i><i></i></div>DataPilot AI</div>
<div class="dp-title">Which sales drive<br><span>the most profit?</span></div>
<div class="dp-copy">Ask questions in plain English, explore your dashboards and forecast demand in one workspace.</div>
<div class="dp-demo"><div class="dp-head"><b>Retail overview</b><small>Sample data</small></div>
<div class="dp-metrics"><div>Total sales<b>930,137</b></div><div>Total profit<b>107,853</b></div><div>Profit margin<b>11.60%</b></div></div>
<div class="dp-head"><b>Revenue by customer</b></div>
<div class="dp-data">C000<div><i style="width:100%"></i></div><b>34,844</b></div>
<div class="dp-data">C003<div><i style="width:64.57%"></i></div><b>22,499</b></div>
<div class="dp-data">C001<div><i style="width:31.23%"></i></div><b>10,883</b></div></div></div>"""
INTRO = '<div class="dp-welcome">Welcome back</div><div class="dp-muted">Log in to your DataPilot AI workspace.</div>'

def call(key, action, payload):
    url = 'https://identitytoolkit.googleapis.com/v1/accounts:' + action + '?' + urlencode({'key':key})
    req = Request(url, data=json.dumps(payload).encode(), headers={'Content-Type':'application/json'})
    with urlopen(req, timeout=12) as response:
        return json.load(response)

def clear():
    st.session_state.clear()
    st.rerun()

def profile(email, name, google=False):
    from html import escape
    label = name or email.partition('@')[0] or 'Member'
    initials = ''.join(word[0] for word in label.split()[:2]).upper()
    with st.sidebar:
        st.markdown('<div style="background:linear-gradient(120deg,#6236BB,#205CC3);color:white;border-radius:50%;width:46px;text-align:center;line-height:46px;font-weight:700">'+escape(initials)+'</div>', unsafe_allow_html=True)
        st.text(label)
        st.text(email)
        if st.button('Log out', key='_dp_logout'):
            if google:
                st.session_state.clear()
                st.logout()
                st.stop()
            clear()


def demo():
    import pandas as pd
    st.title('DataPilot AI · Retail demo')
    st.caption('Illustrative sales data only. Explore how discounts and costs affect profit.')
    if st.button('Exit demo'):
        clear()
    data = pd.DataFrame([
        ('Furniture', 42000, 5600), ('Technology', 58000, 10900),
        ('Office supplies', 32000, 4900), ('Technology', 26000, -850),
        ('Furniture', 18000, -1250), ('Office supplies', 15000, 3100)
    ], columns=['Category','Sales','Profit'])
    choice = st.selectbox('Category', ['All', *data.Category.unique()])
    if choice != 'All':
        data = data[data.Category == choice].copy()
    discount = st.slider('Additional discount (%)', 0, 25, 0)
    reduction = data.Sales * discount / 100
    data['Sales'] = data.Sales - reduction
    data['Profit'] = data.Profit - reduction
    st.caption('Volume and costs stay fixed. Each discount reduces both sales and profit.')
    sales, profit = data.Sales.sum(), data.Profit.sum()
    a,b,c = st.columns(3)
    a.metric('Sales', f'{sales:,.0f}')
    b.metric('Profit', f'{profit:,.0f}')
    c.metric('Margin', f'{profit/sales:.2%}')
    st.bar_chart(data.groupby('Category').sum(), color=['#6236BB','#205CC3'])
    st.dataframe(data, hide_index=True)
    st.stop()


def require_login():
    state = st.session_state
    try:
        auth = st.secrets.get('auth', {})
    except FileNotFoundError:
        auth = {}
    provider = auth.get('google', {})
    ready = all([auth.get('cookie_secret'), auth.get('redirect_uri'),
                 provider.get('client_id'), provider.get('client_secret'),
                 provider.get('server_metadata_url')])
    if ready and getattr(st.user, 'is_logged_in', False):
        if st.user.get('exp', 0) <= time.time() or not st.user.get('email_verified'):
            st.error('Google session expired or email unverified. Please sign out.')
            if st.button('Sign out'):
                state.clear()
                st.logout()
            st.stop()
        profile(st.user.get('email',''), st.user.get('name',''), True)
        return
    if state.get('_dp_until',0) > time.time():
        profile(state.get('_dp_email',''), '')
        return
    if '_dp_until' in state:
        clear()
    if state.get('_dp_demo'):
        demo()
        st.stop()
    st.markdown('<style>'+CSS+'</style>',unsafe_allow_html=True)
    left,right=st.columns([1.08,1],gap='large')
    left.markdown(HERO,unsafe_allow_html=True)
    with right, st.container(key='dp_account'):
        st.markdown(INTRO,unsafe_allow_html=True)
        if ready and st.button('Continue with Google',width='stretch'):
            st.login('google')
            st.stop()
        if st.button('Try demo · Sample data',width='stretch'):
            state.clear()
            state['_dp_demo'] = True
            st.rerun()
        try:
            key=st.secrets['FIREBASE_WEB_API_KEY']
        except (FileNotFoundError,KeyError):
            key=''
        if not key:
            st.warning('Account access needs a Firebase web API key. See SETUP.md.')
        labels=['Log in','Sign up','Forgot password']
        for n,tab in enumerate(st.tabs(labels)):
            with tab, st.form(f'dp_form_{n}',border=False,clear_on_submit=True):
                email=st.text_input('Email',placeholder='you@example.com',key=f'_dp_email{n}').strip()
                if n!=2:
                    password=st.text_input('Password',type='password',placeholder='Your password' if not n else 'At least 8 characters',key=f'_dp_pw{n}')
                if n==1:
                    confirm=st.text_input('Confirm password',type='password',key='_dp_confirm')
                if not st.form_submit_button(labels[n] if n!=2 else 'Send reset link',type='primary',width='stretch',disabled=not key):
                    continue
                if '@' not in email or (n!=2 and not password):
                    st.error('Enter a valid email and complete the required fields.')
                    continue
                if n==1 and (len(password)<8 or password!=confirm):
                    st.error('Use at least 8 characters and match both passwords.')
                    continue
                try:
                    if n==2:
                        try:
                            call(key,'sendOobCode',dict(email=email,requestType='PASSWORD_RESET'))
                        except HTTPError as err:
                            if err.code!=400 or b'EMAIL_NOT_FOUND' not in err.read():
                                raise
                        st.success('If the account exists, check your inbox for a reset link.')
                    elif n==1:
                        call(key,'signUp',dict(email=email,password=password,returnSecureToken=True))
                        st.success('Account created. Open Log in to continue.')
                    else:
                        result=call(key,'signInWithPassword',dict(email=email,password=password,returnSecureToken=True))
                        if not result.get('idToken') or not result.get('localId'):
                            raise ValueError()
                        ttl=min(3600,int(result['expiresIn']))
                        if ttl<=0:
                            raise ValueError()
                        state.clear()
                        state['_dp_email']=result.get('email',email)
                        state['_dp_until']=time.time()+ttl
                        st.rerun()
                except HTTPError:
                    st.error(['Login failed. Check your email and password.','Could not create account. Try logging in or resetting your password.','Could not request a reset. Try again later.'][n])
                except (OSError,ValueError,KeyError):
                    st.error('Account service unavailable. Please try again later.')
    st.stop()
