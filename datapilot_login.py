import json, time
from urllib.request import Request, urlopen
from urllib.parse import urlencode
from urllib.error import HTTPError
import streamlit as st

CSS = """
[data-testid=stHorizontalBlock]:has(.dp-story){align-items:center}
.st-key-dp_google button p:before{content:"";display:inline-block;width:18px;height:18px;margin-right:10px;vertical-align:middle;background:url("https://www.gstatic.com/firebasejs/ui/2.0.0/images/auth/google.svg") center/contain no-repeat}
.st-key-dp_demo_start button{background:#e7f7f4;border:1px solid #9adacc}
.st-key-dp_account .st-key-dp_demo_start button p{color:#08665e;font-weight:600}
@media(max-width:760px){.st-key-dp_account{padding:18px}.dp-story{padding:20px}.dp-demo{display:none}.dp-title{font-size:30px}.st-key-dp_account [role=tablist]{gap:10px}}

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
<div class="dp-metrics"><div>Total sales<b>969,264</b></div><div>Total profit<b>122,490</b></div><div>Profit margin<b>12.64%</b></div></div>
<div class="dp-head"><b>Revenue by customer</b></div>
<div class="dp-data">C225<div><i style="width:100%"></i></div><b>10,967</b></div>
<div class="dp-data">C180<div><i style="width:97.83%"></i></div><b>10,729</b></div>
<div class="dp-data">C050<div><i style="width:85.85%"></i></div><b>9,415</b></div></div></div>"""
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
    from urllib.parse import urlsplit
    label = (name or '').strip() or email.partition('@')[0] or 'Member'
    initials = ''.join(w[0] for w in label.split()[:2]).upper()
    picture = st.user.get('picture', '') if google else ''
    picture = picture or ''
    url = urlsplit(picture)
    allowed = url.scheme == 'https' and url.hostname == 'lh3.googleusercontent.com'
    st.markdown("""
    <style>
    .st-key-dp_identity {background:#182443;border-radius:12px;padding:14px;}
    .st-key-dp_identity :is(label, p, span, a, button, [data-testid="stText"]) {
        color:#f7f9ff !important; -webkit-text-fill-color:#f7f9ff !important;
        overflow-wrap:anywhere;
    }
    .st-key-dp_identity :is(button,a[data-testid]) {
        background:#293c62 !important;border:1px solid #637ba2 !important;
    }
    .st-key-dp_identity button:hover {background:#205cc3 !important}
    .st-key-dp_identity img {display:block;margin:0 auto 8px}
    </style>
    """, unsafe_allow_html=True)
    with st.sidebar:
        st.subheader(':material/analytics: DataPilot AI')
        with st.popover('My account', icon=':material/account_circle:', width='stretch'), st.container(key='dp_identity'):
            st.text(label)
            st.text(email)
            if allowed and st.toggle('Show Google photo', value=True, key='_dp_photo'):
                st.markdown(f'<img src="{escape(picture, quote=True)}" referrerpolicy="no-referrer" width="48" height="48" style="border-radius:50%" alt="{escape(initials)}">', unsafe_allow_html=True)
            else:
                st.markdown('<div style="background:linear-gradient(120deg,#6236BB,#205CC3);color:white;border-radius:50%;width:44px;text-align:center;line-height:44px;font-weight:700">'+escape(initials)+'</div>', unsafe_allow_html=True)
            if google:
                st.link_button('Manage Google account', 'https://myaccount.google.com/')
            elif st.button('Email me a password reset link'):
                try:
                    call(st.secrets['FIREBASE_WEB_API_KEY'], 'sendOobCode',
                         dict(email=email, requestType='PASSWORD_RESET'))
                    st.success('Check your inbox for the reset link.')
                except (OSError, ValueError, KeyError):
                    st.error('Could not send email. Try again later.')
            if st.button('Log out', key='_dp_logout', width='stretch'):
                if google:
                    st.session_state.clear()
                    st.logout()
                    st.stop()
                clear()


def verified(key, token):
    users = call(key, 'lookup', {'idToken': token}).get('users', [])
    return len(users) == 1 and users[0].get('emailVerified') is True


def verification_notice(key, token):
    try:
        call(key, 'sendOobCode', dict(requestType='VERIFY_EMAIL', idToken=token))
        st.info('Check your inbox and spam folder. Follow the verification link, then log in again.')
    except (OSError, ValueError, KeyError):
        st.warning('Verification email unavailable. Wait a few minutes and log in again to retry.')


def password_feedback(value):
    if len(value) < 8:
        return 20, 'Too short. Use at least 8 characters.'
    if len(set(value)) < 5 or value.lower() in ('password', 'password123', '12345678', '123456789'):
        return 30, 'Easy to guess. Choose a longer, unique passphrase.'
    if len(value) < 14:
        return 60, 'Acceptable length. A longer unique passphrase is safer.'
    return 90, 'Good length. Use a unique passphrase.'


def retail_sample():
    import random
    import pandas as pd
    rng = random.Random(32)
    rows = []
    for i in range(1000):
        day = (i * 365) // 1000
        category, margin = rng.choice([('Furniture', 9), ('Technology', 17),
                                       ('Office supplies', 12)])
        sales = rng.randint(80, 1500) + day
        rows.append((pd.Timestamp('2025-01-01') + pd.Timedelta(days=day),
                     category, f'C{rng.randrange(240):03}', sales,
                     round(sales * (margin + rng.randint(-18, 18)) / 100, 2)))
    return pd.DataFrame(rows, columns=['Date', 'Category', 'Customer', 'Sales', 'Profit'])


def scenario(data, discount):
    change = data.Sales * discount / 100
    return data.assign(Sales=(data.Sales-change).round(2),
                       Profit=(data.Profit-change).round(2))


def segments(data, days):
    customers = data.groupby('Customer').agg(
        Orders=('Sales', 'size'), Revenue=('Sales', 'sum'), Last=('Date', 'max'))
    customers['Days since purchase'] = (data.Date.max()-customers.pop('Last')).dt.days
    customers['Segment'] = 'Active repeat'
    customers.loc[customers['Days since purchase'] >= days, 'Segment'] = 'Follow up'
    customers.loc[customers.Orders == 1, 'Segment'] = 'One order'
    return customers


def outlook(data, window):
    import pandas as pd
    monthly = data.resample('MS', on='Date').Sales.sum()
    chart = monthly.to_frame('Historical')
    chart['Forecast'] = monthly.rolling(window).mean().shift()
    chart.loc[monthly.index[-1] + pd.offsets.MonthBegin()] = [
        float('nan'), monthly.tail(window).mean()]
    return chart


def demo():
    st.html('<style>'+CSS+"""
    [data-testid=stMainBlockContainer]{padding-top:4rem;max-width:1280px}
    .dp-banner{background:linear-gradient(110deg,#6236bb,#205cc3);color:white;
      border-radius:16px;padding:22px 26px;font:700 28px/1.3 sans-serif}
    .dp-banner small{display:block;font:400 15px/1.5 sans-serif;margin-top:6px}
    [data-testid=stMetric]{padding:16px;border-radius:14px;border-top:3px solid #6236bb;
      background:linear-gradient(120deg,#efeafb,#fff);color:#182443}
    [data-testid=stColumn]:nth-child(2) [data-testid=stMetric]{border-color:#205cc3;background:#eff5ff}
    [data-testid=stColumn]:nth-child(3) [data-testid=stMetric]{border-color:#087c79;background:#e7f7f4}
    [data-testid=stMetric] *{color:#182443!important}
    [data-testid=stTabs] [aria-selected=true]{color:#087c79;font-weight:700}
    </style><div class="dp-banner">DataPilot AI · Retail dashboard
    <small>1,000 simulated orders · January–December 2025 · Amounts in INR</small></div>""")
    intro, login, signup = st.columns([3,1,1])
    intro.caption('Guest demo · Sample data only. No uploads, databases or AI calls.')
    for col, label in [(login, 'Log in'), (signup, 'Sign up')]:
        if col.button(label, key='demo_'+label.replace(' ', '_'), width='stretch'):
            st.session_state.clear()
            st.session_state['_dp_start_tab'] = label
            st.rerun()
    data = retail_sample()
    purple, blue = '#6236bb', '#205cc3'
    planner, group, forecast = st.tabs(['Profit planner', 'Customer segments', 'Sales forecast'])
    with planner:
        left, right = st.columns(2)
        category = left.selectbox('Category', ['All', *sorted(data.Category.unique())])
        pct = right.slider('Extra discount (%)', 0, 25, 0)
        base = data if category == 'All' else data[data.Category == category]
        result = scenario(base, pct)
        sales, profit = result.Sales.sum(), result.Profit.sum()
        a,b,c = st.columns(3)
        a.metric('Sales', f'₹{sales:,.0f}')
        b.metric('Profit', f'₹{profit:,.0f}')
        c.metric('Margin', f'{profit/sales:.2%}')
        limit = base.Profit.sum()/base.Sales.sum()
        if pct == 0:
            st.info(f'No extra discount applied. With costs and volume fixed, a discount of about {limit:.2%} would bring profit to zero.')
        else:
            st.info(f'At {pct}% off, profit falls by ₹{base.Profit.sum()-profit:,.0f} with costs and volume fixed. Break-even discount is {limit:.2%}.')
        totals = result.groupby('Category')[['Sales','Profit']].sum()
        st.bar_chart(totals, y=['Sales','Profit'], stack=False, color=[purple,blue])
        with st.expander('View scenario totals'):
            st.dataframe(totals.round(2))
    with group:
        st.subheader('Which repeat buyers need a follow-up?')
        days = st.slider('Days since last order', 10, 180, 60)
        customers = segments(data, days)
        target = customers[customers.Segment == 'Follow up']
        a,b,c = st.columns(3)
        a.metric('Customers', len(customers))
        b.metric('Follow up', len(target))
        c.metric('Past sales to this group', f'₹{target.Revenue.sum():,.0f}')
        st.caption(f'All categories, before discounts. Repeat buyers inactive for at least {days} days as of 31 Dec 2025 are flagged.')
        st.bar_chart(customers.Segment.value_counts().rename('Customers'), color='#087c79')
        only = st.checkbox('Show follow-up list only', value=True)
        st.dataframe((target if only else customers).sort_values('Revenue', ascending=False).round(2))
    with forecast:
        st.subheader('What sales might January bring?')
        window = st.slider('Months in moving average', 2, 6, 3)
        chart = outlook(data, window)
        estimate = chart.Forecast.iloc[-1]
        last = chart.Historical.iloc[-2]
        mae = (chart.Historical-chart.Forecast).abs().tail(7).mean()
        a,b,c = st.columns(3)
        a.metric('December 2025', f'₹{last:,.0f}')
        b.metric('January 2026 forecast', f'₹{estimate:,.0f}')
        c.metric('Mean absolute error', f'₹{mae:,.0f}')
        st.info(f'January is projected {estimate/last-1:+.1%} versus December. Each forecast uses only the previous {window} months.')
        st.line_chart(chart, y=['Historical','Forecast'], color=[blue,purple])
        st.caption('All categories, before discounts. Error covers July–December 2025. This baseline does not model seasonality.')
    if st.button('Exit demo'):
        clear()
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
    left,right=st.columns([1.08,1],gap='large',vertical_alignment='center')
    left.markdown(HERO,unsafe_allow_html=True)
    with right, st.container(key='dp_account'):
        st.markdown(INTRO,unsafe_allow_html=True)
        if ready and st.button('Continue with Google',key='dp_google',width='stretch'):
            st.login('google')
            st.stop()
        if st.button('Try live demo · Sample data',key='dp_demo_start',width='stretch'):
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
        for n,tab in enumerate(st.tabs(labels, default=state.pop('_dp_start_tab', 'Log in'))):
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
                if n == 1:
                    score, message = password_feedback(password)
                    st.progress(score, text='Password check · ' + message)
                    if score < 50:
                        continue
                if n==1 and password!=confirm:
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
                        registered = call(key,'signUp',dict(email=email,password=password,returnSecureToken=True))
                        verification_notice(key, registered['idToken'])
                    else:
                        result=call(key,'signInWithPassword',dict(email=email,password=password,returnSecureToken=True))
                        if not result.get('idToken') or not result.get('localId'):
                            raise ValueError()
                        if not verified(key, result['idToken']):
                            st.warning('Verify your email before accessing the workspace.')
                            verification_notice(key, result['idToken'])
                            continue
                        ttl=min(3600,int(result['expiresIn']))
                        if ttl<=0:
                            raise ValueError()
                        state.clear()
                        state['_dp_email']=result.get('email',email)
                        state['_dp_until']=time.time()+ttl
                        st.rerun()
                except HTTPError as err:
                    if err.code == 429:
                        st.error('Too many requests. Wait a few minutes before trying again.')
                        continue
                    st.error(['Login failed. Check your email and password.','Could not create account. Try logging in or resetting your password.','Could not request a reset. Try again later.'][n])
                except (OSError,ValueError,KeyError):
                    st.error('Account service unavailable. Please try again later.')
    st.markdown('<div style="text-align:center;color:#57667d;font-size:14px;margin:20px auto">DataPilot AI · Kaushic Krishnamurthy G</div>', unsafe_allow_html=True)
    st.stop()
