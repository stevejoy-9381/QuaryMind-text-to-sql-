import React, { useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { useAuth, type User } from '../lib/auth';
import { apiPost, ApiError } from '../lib/api';

interface SignupResponse {
  id: number;
  email: string;
  role: 'viewer' | 'analyst' | 'admin';
  created_at: string;
}

interface LoginResponse {
  access_token: string;
  token_type: string;
  expires_in: number;
  user: {
    id: number;
    email: string;
    role: 'viewer' | 'analyst' | 'admin';
  };
}

/**
 * Calm, split-layout Signup screen.
 *
 * Rules:
 * - Left: paper form card on oat.
 * - Right: lilac panel with serif quote and faint animated SQL.
 * - Live password strength rule indicator (10+ characters).
 * - Inline validation and error hints in danger colour.
 * - Ink submit button with skeleton loading state.
 * - Success logs in in-memory and redirects to /app.
 * - 'Use demo account' ghost button only when VITE_DEMO_MODE=true.
 * - Tab order verified, Enter submits, focus ring lilac-deep.
 * - Strictly NO social login or remember-me checkbox.
 */
export function Signup(): React.ReactElement {
  const navigate = useNavigate();
  const { login } = useAuth();

  const [email, setEmail] = useState<string>('');
  const [password, setPassword] = useState<string>('');
  const [showPassword, setShowPassword] = useState<boolean>(false);
  const [isLoading, setIsLoading] = useState<boolean>(false);
  const [error, setError] = useState<{ message: string; hint?: string } | null>(null);

  const isDemoMode = import.meta.env.VITE_DEMO_MODE === 'true';

  // Live password validation rule: 10+ characters
  const hasMinLength = password.length >= 10;

  const handleSubmit = async (e: React.FormEvent): Promise<void> => {
    e.preventDefault();
    setError(null);

    // Inline validation checks
    if (!email.trim()) {
      setError({ message: 'Email address is required.', hint: 'Please enter a valid business email.' });
      return;
    }
    if (!hasMinLength) {
      setError({
        message: 'Password does not meet security requirements.',
        hint: 'Your password must contain at least 10 characters.',
      });
      return;
    }

    setIsLoading(true);
    try {
      // 1. Create account
      await apiPost<SignupResponse>('/auth/signup', {
        email: email.trim().toLowerCase(),
        password,
      });

      // 2. Automatically log in to issue in-memory token
      const authData = await apiPost<LoginResponse>('/auth/login', {
        email: email.trim().toLowerCase(),
        password,
      });

      login(authData.access_token, authData.user as User);
      navigate('/app');
    } catch (err: any) {
      if (err instanceof ApiError) {
        setError({
          message: err.message,
          hint: err.hint || 'Please review your signup details and try again.',
        });
      } else {
        setError({
          message: err.message || 'Registration failed. Please check your network connection.',
          hint: 'Verify the backend service is reachable.',
        });
      }
    } finally {
      setIsLoading(false);
    }
  };

  const handleUseDemo = (): void => {
    setEmail('analyst@querymind.local');
    setPassword('DemoSecretPassword123!');
    setError(null);
  };

  return (
    <div className="min-h-screen bg-oat flex items-center justify-center p-4 sm:p-6 lg:p-8 font-sans text-moss-ink selection:bg-moss-ink selection:text-oat">
      <div className="max-w-4xl w-full grid grid-cols-1 md:grid-cols-12 rounded-[32px] sm:rounded-[36px] overflow-hidden border border-line shadow-warm bg-paper">
        {/* Left Column: Form Card */}
        <div className="md:col-span-7 p-8 sm:p-12 flex flex-col justify-between bg-paper">
          <div>
            {/* Brand Header */}
            <div className="flex items-center gap-2.5 mb-8">
              <Link to="/" className="flex items-center gap-2" tabIndex={-1}>
                <span className="w-8 h-8 rounded-full bg-moss-ink text-oat flex items-center justify-center font-serif text-lg font-bold shadow-soft">
                  Q
                </span>
                <span className="font-serif text-2xl text-espresso font-semibold">
                  QueryMind
                </span>
              </Link>
            </div>

            <h1 className="text-3xl sm:text-4xl font-serif text-espresso mb-2">
              Create your account
            </h1>
            <p className="text-sm font-sans text-moss-soft mb-8">
              Start querying your database in plain English with verified safeguards.
            </p>

            {/* Error Notification */}
            {error && (
              <div
                className="mb-6 p-4 rounded-2xl bg-rose/30 border border-rose text-danger text-xs font-sans space-y-1 animate-fade-in"
                role="alert"
                aria-live="assertive"
              >
                <p className="font-semibold">{error.message}</p>
                {error.hint && <p className="text-moss-soft font-normal">{error.hint}</p>}
              </div>
            )}

            {/* Signup Form */}
            <form onSubmit={handleSubmit} className="space-y-5" noValidate>
              {/* Email Field */}
              <div>
                <label
                  htmlFor="signup-email"
                  className="block text-xs font-mono uppercase tracking-wider text-moss-soft mb-1.5"
                >
                  Email Address
                </label>
                <input
                  id="signup-email"
                  type="email"
                  name="email"
                  autoComplete="email"
                  required
                  tabIndex={1}
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  placeholder="name@company.com"
                  className="w-full px-4 py-3 rounded-xl border border-line bg-oat/40 text-moss-ink text-sm font-sans placeholder:text-moss-soft/50 focus:outline-none focus:ring-2 focus:ring-lilac-deep focus:border-lilac-deep transition-all"
                />
              </div>

              {/* Password Field */}
              <div>
                <label
                  htmlFor="signup-password"
                  className="block text-xs font-mono uppercase tracking-wider text-moss-soft mb-1.5"
                >
                  Password
                </label>
                <div className="relative">
                  <input
                    id="signup-password"
                    type={showPassword ? 'text' : 'password'}
                    name="password"
                    autoComplete="new-password"
                    required
                    tabIndex={2}
                    value={password}
                    onChange={(e) => setPassword(e.target.value)}
                    placeholder="Create a secure password"
                    className="w-full px-4 py-3 pr-12 rounded-xl border border-line bg-oat/40 text-moss-ink text-sm font-sans placeholder:text-moss-soft/50 focus:outline-none focus:ring-2 focus:ring-lilac-deep focus:border-lilac-deep transition-all"
                  />
                  <button
                    type="button"
                    tabIndex={3}
                    onClick={() => setShowPassword((prev) => !prev)}
                    className="absolute right-3 top-1/2 -translate-y-1/2 px-2 py-1 text-xs font-mono text-moss-soft hover:text-moss-ink transition-colors focus:outline-none focus:ring-1 focus:ring-lilac-deep rounded"
                    aria-label={showPassword ? 'Hide password' : 'Show password'}
                  >
                    {showPassword ? 'Hide' : 'Show'}
                  </button>
                </div>

                {/* Live Password Rules Indicator */}
                <div className="mt-2.5 p-3 rounded-xl bg-oat/40 border border-line text-xs font-sans">
                  <span className="block text-[11px] font-mono uppercase text-moss-soft mb-1">
                    Password Requirement:
                  </span>
                  <div className="flex items-center gap-2">
                    <span
                      className={`w-3.5 h-3.5 rounded-full flex items-center justify-center text-[10px] font-bold ${
                        hasMinLength
                          ? 'bg-mint text-mint-deep'
                          : 'bg-oat text-moss-soft border border-line'
                      }`}
                    >
                      {hasMinLength ? '✓' : '•'}
                    </span>
                    <span
                      className={
                        hasMinLength
                          ? 'text-mint-deep font-semibold'
                          : 'text-moss-soft'
                      }
                    >
                      At least 10 characters long
                    </span>
                  </div>
                </div>
              </div>

              {/* Submit Button (Ink) */}
              <button
                type="submit"
                tabIndex={4}
                disabled={isLoading}
                className="w-full py-3.5 px-6 rounded-full bg-moss-ink text-oat text-sm font-sans font-medium hover:opacity-95 active:scale-[0.99] focus:outline-none focus:ring-2 focus:ring-lilac-deep transition-all shadow-soft disabled:opacity-70 disabled:cursor-not-allowed flex items-center justify-center"
              >
                {isLoading ? (
                  <span className="inline-flex items-center gap-2">
                    <span className="w-2 h-2 rounded-full bg-oat animate-ping" />
                    <span className="animate-pulse">Creating Account...</span>
                  </span>
                ) : (
                  'Create Account'
                )}
              </button>
            </form>

            {/* Optional Demo Account Ghost Button */}
            {isDemoMode && (
              <div className="mt-4 pt-4 border-t border-line/60">
                <button
                  type="button"
                  tabIndex={5}
                  onClick={handleUseDemo}
                  className="w-full py-2.5 px-4 rounded-full border border-line text-xs font-sans font-medium text-moss-ink hover:bg-oat/60 focus:outline-none focus:ring-2 focus:ring-lilac-deep transition-all text-center"
                >
                  Use demo account (Analyst)
                </button>
              </div>
            )}
          </div>

          {/* Switch Page Link */}
          <div className="mt-8 pt-6 border-t border-line/60 text-center sm:text-left text-xs font-sans text-moss-soft">
            Already have an account?{' '}
            <Link
              to="/login"
              tabIndex={6}
              className="font-medium text-moss-ink hover:text-espresso underline decoration-line hover:decoration-moss-ink focus:outline-none focus:ring-1 focus:ring-lilac-deep rounded"
            >
              Log in
            </Link>
          </div>
        </div>

        {/* Right Column: Lilac Panel */}
        <div className="md:col-span-5 bg-lilac/70 p-8 sm:p-12 flex flex-col justify-between relative overflow-hidden border-t md:border-t-0 md:border-l border-line">
          {/* Subtle ambient light */}
          <div
            className="w-64 h-64 rounded-full bg-paper/30 blur-2xl absolute -top-12 -right-12 pointer-events-none"
            aria-hidden="true"
          />

          <div className="relative z-10">
            <span className="w-2.5 h-2.5 rounded-full bg-lilac-deep inline-block mb-6 shadow-soft" />
            <blockquote className="font-serif text-2xl sm:text-3xl text-espresso font-semibold leading-tight mb-4">
              &ldquo;Questions in. Verified answers out.&rdquo;
            </blockquote>
            <p className="text-xs sm:text-sm font-sans text-moss-soft leading-relaxed">
              QueryMind connects directly to your read-only schema. First user automatically becomes admin; teammates receive restricted roles.
            </p>
          </div>

          {/* Faint Animated SQL Snippet */}
          <div
            className="relative z-10 mt-8 bg-paper/80 border border-line/80 rounded-2xl p-4 shadow-soft select-none"
            aria-hidden="true"
          >
            <div className="flex items-center justify-between text-[10px] font-mono text-moss-soft mb-2">
              <span>AST_CHECK</span>
              <span className="text-mint-deep font-bold animate-pulse">0 MUTATIONS</span>
            </div>
            <pre className="text-[11px] font-mono text-moss-ink/80 leading-relaxed overflow-hidden">
              <code>{`SELECT branch_id, SUM(amount)
FROM branch_orders
WHERE status = 'verified'
GROUP BY 1 ORDER BY 2 DESC;`}</code>
            </pre>
          </div>
        </div>
      </div>
    </div>
  );
}

export default Signup;
