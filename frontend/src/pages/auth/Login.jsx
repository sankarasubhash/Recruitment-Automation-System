import { useState } from "react";
import "../../styles/Login.css";

export default function Login() {
  const [role, setRole] = useState("Recruiter");

  return (
    <main className="login-page">
      <section className="login-card">
        <h1>Recruitment Automation</h1>
        <p>Select your role to sign in.</p>

        <div className="role-options">
          {["Recruiter", "Candidate"].map((item) => (
            <button
              key={item}
              type="button"
              className={role === item ? "role active" : "role"}
              onClick={() => setRole(item)}
            >
              {item}
            </button>
          ))}
        </div>

        <form onSubmit={(event) => event.preventDefault()}>
          <label htmlFor="email">Email</label>
          <input id="email" type="email" required />

          <label htmlFor="password">Password</label>
          <input id="password" type="password" required />

          <button className="sign-in" type="submit">
            Sign in as {role}
          </button>
        </form>
      </section>
    </main>
  );
}