import { FormEvent, useEffect, useMemo, useState } from "react";
import api, { setAuthToken } from "./api";
import {
  AccountStatus, DashboardStats, Device, DeviceStatus, IPAssignment,
  NetworkSession, Registration, RegistrationStatus, Role, User,
} from "./types";

type Page = "dashboard" | "users" | "registrations" | "devices" | "sessions" | "settings";

function errorMessage(error: unknown): string {
  const candidate = error as { response?: { data?: { detail?: string } } };
  return candidate.response?.data?.detail || "The request failed. Check the API connection.";
}

function formatDate(value: string | null): string {
  if (!value) return "-";
  return new Date(value).toLocaleString();
}

function StatusBadge({ status }: { status: string }) {
  return <span className={`badge badge-${status}`}>{status.replaceAll("_", " ")}</span>;
}

function Loading() {
  return <div className="loading" role="status">Loading live data...</div>;
}

function EmptyState({ message }: { message: string }) {
  return <div className="empty-state">{message}</div>;
}

function ErrorBanner({ message }: { message: string }) {
  return message ? <div className="error-banner" role="alert">{message}</div> : null;
}

function LoginPage({ onLogin }: { onLogin: (token: string) => void }) {
  const [institutionalId, setInstitutionalId] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function submit(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    setError("");
    try {
      const response = await api.post("/auth/login", {
        institutional_id: institutionalId,
        password,
      });
      onLogin(response.data.access_token);
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  }

  return (
    <main className="login-page">
      <section className="login-card">
        <div className="brand-mark">CNS</div>
        <p className="eyebrow">CampusNet Sentinel</p>
        <h1>Network administration</h1>
        <p className="muted">Sign in with an active IT administrator account.</p>
        <ErrorBanner message={error} />
        <form onSubmit={submit} className="form-stack">
          <label>
            Institutional ID
            <input value={institutionalId} onChange={(e) => setInstitutionalId(e.target.value)}
              required autoComplete="username" />
          </label>
          <label>
            Password
            <input type="password" value={password} onChange={(e) => setPassword(e.target.value)}
              required autoComplete="current-password" />
          </label>
          <button className="primary" disabled={busy}>{busy ? "Signing in..." : "Sign in"}</button>
        </form>
      </section>
    </main>
  );
}

function DashboardPage() {
  const [stats, setStats] = useState<DashboardStats | null>(null);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    api.get("/dashboard/stats")
      .then((response) => setStats(response.data))
      .catch((err) => setError(errorMessage(err)))
      .finally(() => setLoading(false));
  }, []);

  if (loading) return <Loading />;
  if (error) return <ErrorBanner message={error} />;
  if (!stats) return <EmptyState message="No dashboard statistics available." />;

  const cards = [
    ["Total users", stats.total_users],
    ["Students", stats.student_count],
    ["Faculty", stats.faculty_count],
    ["Guests", stats.guest_count],
    ["Active accounts", stats.active_accounts],
    ["Registered devices", stats.registered_devices],
    ["Active sessions", stats.active_sessions],
    ["Pending registrations", stats.pending_registrations],
  ];

  return (
    <section>
      <header className="page-header">
        <div><p className="eyebrow">Overview</p><h1>Network administration dashboard</h1></div>
      </header>
      <div className="stat-grid">
        {cards.map(([label, value]) => (
          <article className="stat-card" key={String(label)}>
            <span>{label}</span><strong>{value}</strong>
          </article>
        ))}
      </div>
    </section>
  );
}

function UserCreateForm({ onCreated }: { onCreated: () => void }) {
  const [form, setForm] = useState({
    institutional_id: "", full_name: "", email: "", password: "",
    role: "student", department: "",
  });
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function submit(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    setError("");
    try {
      await api.post("/users/register", form);
      setForm({ institutional_id: "", full_name: "", email: "", password: "",
        role: "student", department: "" });
      onCreated();
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  }

  return (
    <form className="panel form-grid" onSubmit={submit}>
      <h2>Add user</h2>
      <ErrorBanner message={error} />
      <label>Institutional ID<input value={form.institutional_id}
        onChange={(e) => setForm({ ...form, institutional_id: e.target.value })} required /></label>
      <label>Full name<input value={form.full_name}
        onChange={(e) => setForm({ ...form, full_name: e.target.value })} required /></label>
      <label>Email<input type="email" value={form.email}
        onChange={(e) => setForm({ ...form, email: e.target.value })} required /></label>
      <label>Password<input type="password" minLength={8} value={form.password}
        onChange={(e) => setForm({ ...form, password: e.target.value })} required /></label>
      <label>Role<select value={form.role}
        onChange={(e) => setForm({ ...form, role: e.target.value })}>
        <option value="student">Student</option><option value="faculty">Faculty</option>
        <option value="guest">Guest</option>
      </select></label>
      <label>Department<input value={form.department}
        onChange={(e) => setForm({ ...form, department: e.target.value })} required /></label>
      <button className="primary" disabled={busy}>{busy ? "Adding..." : "Add user"}</button>
    </form>
  );
}

function UserEditForm({ user, onSave, onCancel }: {
  user: User; onSave: (data: Partial<User>) => Promise<void>; onCancel: () => void;
}) {
  const [form, setForm] = useState({
    full_name: user.full_name, email: user.email || "", role: user.role,
    department: user.department || "",
  });
  const [busy, setBusy] = useState(false);

  async function submit(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    try {
      await onSave(form);
    } finally {
      setBusy(false);
    }
  }

  return (
    <form className="panel form-grid" onSubmit={submit}>
      <h2>Edit {user.full_name}</h2>
      <label>Full name<input value={form.full_name}
        onChange={(e) => setForm({ ...form, full_name: e.target.value })} required /></label>
      <label>Email<input type="email" value={form.email}
        onChange={(e) => setForm({ ...form, email: e.target.value })} required /></label>
      <label>Role<select value={form.role}
        onChange={(e) => setForm({ ...form, role: e.target.value as Role })}>
        <option value="student">Student</option><option value="faculty">Faculty</option>
        <option value="guest">Guest</option><option value="it_admin">IT Administrator</option>
      </select></label>
      <label>Department<input value={form.department}
        onChange={(e) => setForm({ ...form, department: e.target.value })} /></label>
      <div className="button-row">
        <button className="primary" disabled={busy}>{busy ? "Saving..." : "Save changes"}</button>
        <button type="button" className="secondary" onClick={onCancel}>Cancel</button>
      </div>
    </form>
  );
}

function UsersPage() {
  const [users, setUsers] = useState<User[]>([]);
  const [search, setSearch] = useState("");
  const [role, setRole] = useState("");
  const [status, setStatus] = useState("");
  const [showCreate, setShowCreate] = useState(false);
  const [editing, setEditing] = useState<User | null>(null);
  const [details, setDetails] = useState<User | null>(null);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);

  async function load() {
    setLoading(true);
    setError("");
    try {
      const response = await api.get("/users", { params: {
        search: search || undefined, role: role || undefined,
        account_status: status || undefined,
      } });
      setUsers(response.data);
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => { void load(); }, []);

  async function saveEdit(data: Partial<User>) {
    if (!editing) return;
    setError("");
    try {
      await api.put(`/users/${editing.id}`, data);
      setEditing(null);
      await load();
    } catch (err) {
      setError(errorMessage(err));
    }
  }

  async function toggleStatus(user: User) {
    const next: AccountStatus = user.account_status === "active" ? "inactive" : "active";
    if (!window.confirm(`Set ${user.full_name} to ${next}?`)) return;
    try {
      await api.patch(`/users/${user.id}/status`, { account_status: next });
      await load();
    } catch (err) {
      setError(errorMessage(err));
    }
  }

  return (
    <section>
      <header className="page-header">
        <div><p className="eyebrow">Identity</p><h1>User management</h1></div>
        <button className="primary" onClick={() => setShowCreate(!showCreate)}>
          {showCreate ? "Close form" : "Add user"}
        </button>
      </header>
      <ErrorBanner message={error} />
      {showCreate && <UserCreateForm onCreated={() => { setShowCreate(false); void load(); }} />}
      {editing && <UserEditForm user={editing} onSave={saveEdit}
        onCancel={() => setEditing(null)} />}
      <div className="toolbar">
        <input placeholder="Search name or institutional ID" value={search}
          onChange={(e) => setSearch(e.target.value)} />
        <select value={role} onChange={(e) => setRole(e.target.value)}>
          <option value="">All roles</option><option value="student">Student</option>
          <option value="faculty">Faculty</option><option value="guest">Guest</option>
          <option value="it_admin">IT Administrator</option>
        </select>
        <select value={status} onChange={(e) => setStatus(e.target.value)}>
          <option value="">All statuses</option><option value="active">Active</option>
          <option value="inactive">Inactive</option><option value="suspended">Suspended</option>
        </select>
        <button className="secondary" onClick={() => void load()}>Apply filters</button>
      </div>
      {loading ? <Loading /> : users.length === 0 ? <EmptyState message="No users match the filters." /> :
        <div className="table-wrap"><table>
          <thead><tr><th>User</th><th>Institutional ID</th><th>Role</th><th>Status</th><th>Actions</th></tr></thead>
          <tbody>{users.map((user) => (
            <tr key={user.id}>
              <td><strong>{user.full_name}</strong><small>{user.email}</small></td>
              <td>{user.institutional_id}</td><td><StatusBadge status={user.role} /></td>
              <td><StatusBadge status={user.account_status} /></td>
              <td><div className="button-row">
                <button className="link" onClick={() => setDetails(user)}>Details</button>
                <button className="link" onClick={() => setEditing(user)}>Edit</button>
                <button className="link" onClick={() => void toggleStatus(user)}>
                  {user.account_status === "active" ? "Deactivate" : "Activate"}
                </button>
              </div></td>
            </tr>
          ))}</tbody>
        </table></div>}
      {details && <div className="panel details-panel">
        <h2>User details</h2>
        <p><strong>{details.full_name}</strong> ({details.institutional_id})</p>
        <p>{details.email || "No email"} · {details.department || "No department"}</p>
        <p>Role: {details.role} · Status: {details.account_status}</p>
        <button className="secondary" onClick={() => setDetails(null)}>Close</button>
      </div>}
    </section>
  );
}

function RegistrationCreateForm({ onCreated }: { onCreated: () => void }) {
  const [form, setForm] = useState({
    institutional_id: "", full_name: "", email: "", password: "",
    requested_role: "student", department: "",
  });
  const [error, setError] = useState("");

  async function submit(event: FormEvent) {
    event.preventDefault();
    setError("");
    try {
      await api.post("/registrations", form);
      setForm({ institutional_id: "", full_name: "", email: "", password: "",
        requested_role: "student", department: "" });
      onCreated();
    } catch (err) {
      setError(errorMessage(err));
    }
  }

  return (
    <form className="panel form-grid" onSubmit={submit}>
      <h2>Submit registration request</h2><ErrorBanner message={error} />
      <label>Institutional ID<input value={form.institutional_id}
        onChange={(e) => setForm({ ...form, institutional_id: e.target.value })} required /></label>
      <label>Full name<input value={form.full_name}
        onChange={(e) => setForm({ ...form, full_name: e.target.value })} required /></label>
      <label>Email<input type="email" value={form.email}
        onChange={(e) => setForm({ ...form, email: e.target.value })} required /></label>
      <label>Password<input type="password" minLength={8} value={form.password}
        onChange={(e) => setForm({ ...form, password: e.target.value })} required /></label>
      <label>Requested role<select value={form.requested_role}
        onChange={(e) => setForm({ ...form, requested_role: e.target.value })}>
        <option value="student">Student</option><option value="faculty">Faculty</option>
        <option value="guest">Guest</option>
      </select></label>
      <label>Department<input value={form.department}
        onChange={(e) => setForm({ ...form, department: e.target.value })} required /></label>
      <button className="primary">Submit request</button>
    </form>
  );
}

function RegistrationsPage() {
  const [requests, setRequests] = useState<Registration[]>([]);
  const [filter, setFilter] = useState("pending");
  const [showCreate, setShowCreate] = useState(false);
  const [selected, setSelected] = useState<Registration | null>(null);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);

  async function load() {
    setLoading(true);
    setError("");
    try {
      const response = await api.get("/registrations", {
        params: { status: filter || undefined },
      });
      setRequests(response.data);
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => { void load(); }, [filter]);

  async function approve(request: Registration) {
    if (!window.confirm(`Approve ${request.full_name}?`)) return;
    try {
      await api.patch(`/registrations/${request.id}/approve`);
      await load();
    } catch (err) {
      setError(errorMessage(err));
    }
  }

  async function reject(request: Registration) {
    const reason = window.prompt("Rejection reason");
    if (!reason) return;
    try {
      await api.patch(`/registrations/${request.id}/reject`, { reason });
      await load();
    } catch (err) {
      setError(errorMessage(err));
    }
  }

  return (
    <section>
      <header className="page-header">
        <div><p className="eyebrow">Onboarding</p><h1>Registration management</h1></div>
        <button className="primary" onClick={() => setShowCreate(!showCreate)}>
          {showCreate ? "Close form" : "New request"}
        </button>
      </header>
      <ErrorBanner message={error} />
      {showCreate && <RegistrationCreateForm onCreated={() => {
        setShowCreate(false); setFilter("pending"); void load();
      }} />}
      <div className="toolbar">
        <select value={filter} onChange={(e) => setFilter(e.target.value)}>
          <option value="">All statuses</option><option value="pending">Pending</option>
          <option value="approved">Approved</option><option value="rejected">Rejected</option>
        </select>
      </div>
      {loading ? <Loading /> : requests.length === 0 ?
        <EmptyState message="No registration requests for this status." /> :
        <div className="table-wrap"><table>
          <thead><tr><th>Applicant</th><th>Role</th><th>Department</th><th>Status</th><th>Actions</th></tr></thead>
          <tbody>{requests.map((request) => (
            <tr key={request.id}>
              <td><strong>{request.full_name}</strong><small>{request.email}</small></td>
              <td><StatusBadge status={request.requested_role} /></td>
              <td>{request.department}</td>
              <td><StatusBadge status={request.registration_status} /></td>
              <td><div className="button-row">
                <button className="link" onClick={() => setSelected(request)}>Details</button>
                {request.registration_status === "pending" && <>
                  <button className="link" onClick={() => void approve(request)}>Approve</button>
                  <button className="link danger" onClick={() => void reject(request)}>Reject</button>
                </>}
              </div></td>
            </tr>
          ))}</tbody>
        </table></div>}
      {selected && <div className="panel details-panel">
        <h2>Registration details</h2>
        <p><strong>{selected.full_name}</strong> · {selected.institutional_id}</p>
        <p>{selected.email} · {selected.department}</p>
        <p>Submitted: {formatDate(selected.submitted_at)}</p>
        {selected.rejection_reason && <p>Reason: {selected.rejection_reason}</p>}
        <button className="secondary" onClick={() => setSelected(null)}>Close</button>
      </div>}
    </section>
  );
}

function DevicesPage() {
  const [devices, setDevices] = useState<Device[]>([]);
  const [users, setUsers] = useState<User[]>([]);
  const [form, setForm] = useState({
    user_id: "", device_identifier: "", device_name: "", mac_address: "", device_type: "laptop",
  });
  const [editing, setEditing] = useState<Device | null>(null);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);

  async function load() {
    setLoading(true);
    setError("");
    try {
      const [deviceResponse, userResponse] = await Promise.all([
        api.get("/devices"), api.get("/users"),
      ]);
      setDevices(deviceResponse.data);
      setUsers(userResponse.data);
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => { void load(); }, []);

  async function submit(event: FormEvent) {
    event.preventDefault();
    setError("");
    try {
      await api.post("/devices", { ...form, user_id: Number(form.user_id),
        mac_address: form.mac_address || null });
      setForm({ user_id: "", device_identifier: "", device_name: "",
        mac_address: "", device_type: "laptop" });
      await load();
    } catch (err) {
      setError(errorMessage(err));
    }
  }

  async function updateDevice(data: Partial<Device>) {
    if (!editing) return;
    try {
      await api.put(`/devices/${editing.id}`, data);
      setEditing(null);
      await load();
    } catch (err) {
      setError(errorMessage(err));
    }
  }

  const userMap = useMemo(() => new Map(users.map((user) => [user.id, user])), [users]);

  return (
    <section>
      <header className="page-header"><div><p className="eyebrow">Endpoints</p>
        <h1>Device management</h1></div></header>
      <ErrorBanner message={error} />
      <form className="panel form-grid" onSubmit={submit}>
        <h2>Register device</h2>
        <label>Associated user<select value={form.user_id}
          onChange={(e) => setForm({ ...form, user_id: e.target.value })} required>
          <option value="">Select user</option>{users.map((user) =>
            <option key={user.id} value={user.id}>{user.full_name} ({user.institutional_id})</option>)}
        </select></label>
        <label>Device identifier<input value={form.device_identifier}
          onChange={(e) => setForm({ ...form, device_identifier: e.target.value })} required /></label>
        <label>Device name<input value={form.device_name}
          onChange={(e) => setForm({ ...form, device_name: e.target.value })} required /></label>
        <label>MAC address<input value={form.mac_address}
          onChange={(e) => setForm({ ...form, mac_address: e.target.value })} /></label>
        <label>Device type<select value={form.device_type}
          onChange={(e) => setForm({ ...form, device_type: e.target.value })}>
          <option value="laptop">Laptop</option><option value="phone">Phone</option>
          <option value="tablet">Tablet</option><option value="other">Other</option>
        </select></label>
        <button className="primary">Register device</button>
      </form>
      {editing && <DeviceEditForm device={editing} onSave={updateDevice}
        onCancel={() => setEditing(null)} />}
      {loading ? <Loading /> : devices.length === 0 ? <EmptyState message="No devices registered." /> :
        <div className="table-wrap"><table>
          <thead><tr><th>Device</th><th>Identifier</th><th>Associated user</th><th>Type</th><th>Status</th><th>Actions</th></tr></thead>
          <tbody>{devices.map((device) => (
            <tr key={device.id}>
              <td><strong>{device.device_name}</strong><small>{device.mac_address || "No MAC"}</small></td>
              <td>{device.device_identifier}</td>
              <td>{userMap.get(device.user_id)?.full_name || `User ${device.user_id}`}</td>
              <td>{device.device_type}</td><td><StatusBadge status={device.registration_status} /></td>
              <td><button className="link" onClick={() => setEditing(device)}>Edit</button></td>
            </tr>
          ))}</tbody>
        </table></div>}
    </section>
  );
}

function DeviceEditForm({ device, onSave, onCancel }: {
  device: Device; onSave: (data: Partial<Device>) => Promise<void>; onCancel: () => void;
}) {
  const [form, setForm] = useState({
    device_name: device.device_name, mac_address: device.mac_address || "",
    device_type: device.device_type, registration_status: device.registration_status,
  });

  async function submit(event: FormEvent) {
    event.preventDefault();
    await onSave({ ...form, mac_address: form.mac_address || null });
  }

  return (
    <form className="panel form-grid" onSubmit={submit}>
      <h2>Edit device</h2>
      <label>Device name<input value={form.device_name}
        onChange={(e) => setForm({ ...form, device_name: e.target.value })} /></label>
      <label>MAC address<input value={form.mac_address}
        onChange={(e) => setForm({ ...form, mac_address: e.target.value })} /></label>
      <label>Device type<input value={form.device_type}
        onChange={(e) => setForm({ ...form, device_type: e.target.value })} /></label>
      <label>Status<select value={form.registration_status}
        onChange={(e) => setForm({ ...form,
          registration_status: e.target.value as DeviceStatus })}>
        <option value="registered">Registered</option>
        <option value="suspended">Suspended</option><option value="retired">Retired</option>
      </select></label>
      <div className="button-row"><button className="primary">Save</button>
        <button type="button" className="secondary" onClick={onCancel}>Cancel</button></div>
    </form>
  );
}

function SessionsPage() {
  const [sessions, setSessions] = useState<NetworkSession[]>([]);
  const [assignments, setAssignments] = useState<IPAssignment[]>([]);
  const [users, setUsers] = useState<User[]>([]);
  const [devices, setDevices] = useState<Device[]>([]);
  const [activeOnly, setActiveOnly] = useState(true);
  const [sessionForm, setSessionForm] = useState({
    user_id: "", device_id: "", acct_session_id: "", access_type: "wifi", ip_address: "",
  });
  const [assignmentForm, setAssignmentForm] = useState({ session_id: "", ip_address: "" });
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);

  async function load() {
    setLoading(true);
    setError("");
    try {
      const [sessionResponse, assignmentResponse, userResponse, deviceResponse] =
        await Promise.all([
          api.get(activeOnly ? "/sessions/active" : "/sessions"),
          api.get("/ip-assignments"), api.get("/users"), api.get("/devices"),
        ]);
      setSessions(sessionResponse.data);
      setAssignments(assignmentResponse.data);
      setUsers(userResponse.data);
      setDevices(deviceResponse.data);
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => { void load(); }, [activeOnly]);

  async function createSession(event: FormEvent) {
    event.preventDefault();
    setError("");
    try {
      await api.post("/sessions", {
        user_id: Number(sessionForm.user_id),
        device_id: sessionForm.device_id ? Number(sessionForm.device_id) : null,
        acct_session_id: sessionForm.acct_session_id,
        access_type: sessionForm.access_type,
        ip_address: sessionForm.ip_address || null,
      });
      setSessionForm({ user_id: "", device_id: "", acct_session_id: "",
        access_type: "wifi", ip_address: "" });
      await load();
    } catch (err) {
      setError(errorMessage(err));
    }
  }

  async function assignIP(event: FormEvent) {
    event.preventDefault();
    setError("");
    try {
      await api.post("/ip-assignments", {
        session_id: Number(assignmentForm.session_id),
        ip_address: assignmentForm.ip_address,
      });
      setAssignmentForm({ session_id: "", ip_address: "" });
      await load();
    } catch (err) {
      setError(errorMessage(err));
    }
  }

  async function releaseAssignment(assignment: IPAssignment) {
    if (!window.confirm(`Release ${assignment.ip_address}?`)) return;
    try {
      await api.patch(`/ip-assignments/${assignment.id}/release`);
      await load();
    } catch (err) {
      setError(errorMessage(err));
    }
  }

  const userMap = useMemo(() => new Map(users.map((user) => [user.id, user])), [users]);
  const deviceMap = useMemo(() => new Map(devices.map((device) => [device.id, device])), [devices]);

  return (
    <section>
      <header className="page-header"><div><p className="eyebrow">Connectivity</p>
        <h1>Session and IP management</h1></div></header>
      <ErrorBanner message={error} />
      <div className="form-grid panel">
        <h2>Create network session</h2>
        <form className="form-grid" onSubmit={createSession}>
          <label>User<select value={sessionForm.user_id}
            onChange={(e) => setSessionForm({ ...sessionForm, user_id: e.target.value })} required>
            <option value="">Select user</option>{users.map((user) =>
              <option key={user.id} value={user.id}>{user.full_name}</option>)}
          </select></label>
          <label>Device<select value={sessionForm.device_id}
            onChange={(e) => setSessionForm({ ...sessionForm, device_id: e.target.value })}>
            <option value="">No device</option>{devices.filter((d) => String(d.user_id) === sessionForm.user_id)
              .map((device) => <option key={device.id} value={device.id}>{device.device_name}</option>)}
          </select></label>
          <label>Session identifier<input value={sessionForm.acct_session_id}
            onChange={(e) => setSessionForm({ ...sessionForm, acct_session_id: e.target.value })} required /></label>
          <label>Access type<select value={sessionForm.access_type}
            onChange={(e) => setSessionForm({ ...sessionForm, access_type: e.target.value })}>
            <option value="wifi">Wi-Fi</option><option value="ethernet">Ethernet</option>
            <option value="vpn">VPN</option>
          </select></label>
          <label>Initial IP address<input value={sessionForm.ip_address}
            onChange={(e) => setSessionForm({ ...sessionForm, ip_address: e.target.value })} /></label>
          <button className="primary">Create session</button>
        </form>
      </div>
      <form className="panel form-grid" onSubmit={assignIP}>
        <h2>Assign IP to session</h2>
        <label>Session<select value={assignmentForm.session_id}
          onChange={(e) => setAssignmentForm({ ...assignmentForm, session_id: e.target.value })} required>
          <option value="">Select session</option>{sessions.map((session) =>
            <option key={session.id} value={session.id}>{session.acct_session_id}</option>)}
        </select></label>
        <label>IP address<input value={assignmentForm.ip_address}
          onChange={(e) => setAssignmentForm({ ...assignmentForm, ip_address: e.target.value })} required /></label>
        <button className="primary">Assign IP</button>
      </form>
      <div className="toolbar">
        <button className={activeOnly ? "primary" : "secondary"} onClick={() => setActiveOnly(true)}>Active</button>
        <button className={!activeOnly ? "primary" : "secondary"} onClick={() => setActiveOnly(false)}>History</button>
      </div>
      {loading ? <Loading /> : sessions.length === 0 ? <EmptyState message="No sessions for this view." /> :
        <div className="table-wrap"><table>
          <thead><tr><th>Session</th><th>User</th><th>Device</th><th>IP</th><th>Started</th><th>Status</th></tr></thead>
          <tbody>{sessions.map((session) => (
            <tr key={session.id}>
              <td><strong>{session.acct_session_id}</strong><small>{session.access_type}</small></td>
              <td>{userMap.get(session.user_id)?.full_name || `User ${session.user_id}`}</td>
              <td>{session.device_id ? deviceMap.get(session.device_id)?.device_name || `Device ${session.device_id}` : "No device"}</td>
              <td>{session.ip_address || "-"}</td><td>{formatDate(session.start_time)}</td>
              <td><StatusBadge status={session.session_status} /></td>
            </tr>
          ))}</tbody>
        </table></div>}
      <h2>IP assignment history</h2>
      {assignments.length === 0 ? <EmptyState message="No IP assignments recorded." /> :
        <div className="table-wrap"><table>
          <thead><tr><th>IP address</th><th>Family</th><th>Session</th><th>Assigned</th><th>Status</th><th>Action</th></tr></thead>
          <tbody>{assignments.map((assignment) => (
            <tr key={assignment.id}>
              <td>{assignment.ip_address}</td><td>{assignment.address_family}</td>
              <td>{assignment.session_id}</td><td>{formatDate(assignment.assigned_at)}</td>
              <td><StatusBadge status={assignment.assignment_status} /></td>
              <td>{assignment.assignment_status === "assigned" &&
                <button className="link" onClick={() => void releaseAssignment(assignment)}>Release</button>}</td>
            </tr>
          ))}</tbody>
        </table></div>}
    </section>
  );
}

function SettingsPage({ onLogout }: { onLogout: () => void }) {
  const [health, setHealth] = useState("");
  const [error, setError] = useState("");

  useEffect(() => {
    api.get("/health")
      .then((response) => setHealth(response.data.status))
      .catch((err) => setError(errorMessage(err)));
  }, []);

  return (
    <section>
      <header className="page-header"><div><p className="eyebrow">System</p>
        <h1>Settings and connection</h1></div></header>
      <div className="panel settings-panel">
        <h2>API connection</h2>
        <p>API base: <code>{import.meta.env.VITE_API_URL || "/api"}</code></p>
        <p>Health: {health ? <StatusBadge status={health} /> : "Checking..."}</p>
        <ErrorBanner message={error} />
        <button className="secondary" onClick={onLogout}>Sign out</button>
      </div>
    </section>
  );
}

function App() {
  const [token, setToken] = useState<string | null>(() => localStorage.getItem("campusnet-token"));
  const [page, setPage] = useState<Page>("dashboard");

  useEffect(() => {
    setAuthToken(token);
    if (token) localStorage.setItem("campusnet-token", token);
    else localStorage.removeItem("campusnet-token");
  }, [token]);

  useEffect(() => {
    const expire = () => setToken(null);
    window.addEventListener("campusnet-auth-expired", expire);
    return () => window.removeEventListener("campusnet-auth-expired", expire);
  }, []);

  if (!token) return <LoginPage onLogin={setToken} />;

  const menu: Array<[Page, string]> = [
    ["dashboard", "Dashboard"], ["users", "Users"], ["registrations", "Registrations"],
    ["devices", "Devices"], ["sessions", "Sessions"], ["settings", "Settings"],
  ];

  return (
    <div className="app-shell">
      <aside className="sidebar">
        <div className="brand"><span className="brand-mark">CNS</span><strong>CampusNet</strong></div>
        <nav>{menu.map(([key, label]) =>
          <button key={key} className={page === key ? "active" : ""}
            onClick={() => setPage(key)}>{label}</button>)}</nav>
        <button className="signout" onClick={() => setToken(null)}>Sign out</button>
      </aside>
      <main className="content">
        {page === "dashboard" && <DashboardPage />}
        {page === "users" && <UsersPage />}
        {page === "registrations" && <RegistrationsPage />}
        {page === "devices" && <DevicesPage />}
        {page === "sessions" && <SessionsPage />}
        {page === "settings" && <SettingsPage onLogout={() => setToken(null)} />}
      </main>
    </div>
  );
}

export default App;
