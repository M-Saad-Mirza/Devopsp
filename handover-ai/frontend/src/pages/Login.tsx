import { useState } from 'react';
import { useAuth } from '../context';
import { Button, ErrorBanner, Field, useAction } from '../components/UI';
import { Icon } from '../components/Icon';
export default function Login() {
  const { login } = useAuth();
  const [username, setUsername] = useState(''),
    [password, setPassword] = useState(''),
    [show, setShow] = useState(false);
  const action = useAction();
  return (
    <main className="login-page">
      <section className="login-story">
        <div className="brand">
          <span className="brand-mark">
            H
            <span>
              <svg viewBox="0 0 16 16" fill="none" stroke="currentColor" strokeWidth="2">
                <path d="M3 13 13 3M5 3h8v8" />
              </svg>
            </span>
          </span>
          <strong>
            handover<span>ai</span>
          </strong>
        </div>
        <div className="login-story-content">
          <span className="login-eyebrow">KEEP THE KNOWLEDGE. MOVE FORWARD.</span>
          <h1>
            Good projects deserve
            <br />
            <span>great handovers.</span>
          </h1>
          <p>
            Give your team one place for documents, meeting decisions, and the answers that keep
            work moving.
          </p>
          <div className="login-flow">
            <div>
              <span>
                <Icon name="file" />
              </span>
              <strong>Collect</strong>
              <small>Your project knowledge</small>
            </div>
            <i />
            <div>
              <span>
                <Icon name="shield" />
              </span>
              <strong>Review</strong>
              <small>Changes with confidence</small>
            </div>
            <i />
            <div>
              <span>
                <Icon name="spark" />
              </span>
              <strong>Continue</strong>
              <small>Answers with sources</small>
            </div>
          </div>
        </div>
        <p className="login-footer">
          <Icon name="lock" size={15} /> Local workspace · Role-based access · Your team in control
        </p>
      </section>
      <section className="login-form-area">
        <div className="login-form-card">
          <div className="small-label">YOUR TEAM WORKSPACE</div>
          <h2>Welcome back.</h2>
          <p>Sign in to pick up where your team left off.</p>
          <form
            onSubmit={(e) => {
              e.preventDefault();
              void action.run(() => login(username.trim(), password));
            }}
          >
            <Field label="Username">
              <input
                required
                autoComplete="username"
                autoFocus
                value={username}
                onChange={(e) => setUsername(e.target.value)}
                placeholder="Enter your username"
                maxLength={100}
              />
            </Field>
            <Field label="Password">
              <div className="password-input">
                <input
                  required
                  autoComplete="current-password"
                  type={show ? 'text' : 'password'}
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  placeholder="Enter your password"
                />
                <button
                  type="button"
                  aria-label={show ? 'Hide password' : 'Show password'}
                  onClick={() => setShow(!show)}
                >
                  <Icon name={show ? 'lock' : 'eye'} size={18} />
                </button>
              </div>
            </Field>
            <ErrorBanner message={action.error} />
            <Button type="submit" busy={action.busy} className="full-width" icon="arrow">
              Sign in to workspace
            </Button>
          </form>
          <div className="login-help">
            <Icon name="info" size={17} />
            <p>
              Your administrator creates your account. If you cannot sign in, ask them to check your
              username or reset your password.
            </p>
          </div>
        </div>
        <span className="login-version">Handover AI · Project knowledge, connected.</span>
      </section>
    </main>
  );
}
