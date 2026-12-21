export type Role = "student" | "faculty" | "it_admin" | "guest";
export type AccountStatus = "active" | "inactive" | "suspended";
export type RegistrationStatus = "pending" | "approved" | "rejected";
export type DeviceStatus = "registered" | "suspended" | "retired";
export type SessionStatus = "active" | "ended" | "suspended";
export type AssignmentStatus = "assigned" | "released";

export interface User {
  id: number;
  institutional_id: string;
  full_name: string;
  email: string | null;
  role: Role;
  department: string | null;
  account_status: AccountStatus;
  created_at: string;
  updated_at: string;
}

export interface Registration {
  id: number;
  institutional_id: string;
  full_name: string;
  email: string;
  requested_role: Exclude<Role, "it_admin">;
  department: string;
  registration_status: RegistrationStatus;
  submitted_at: string;
  reviewed_at: string | null;
  reviewed_by: string | null;
  rejection_reason: string | null;
  user_id: number | null;
}

export interface Device {
  id: number;
  user_id: number;
  device_identifier: string;
  device_name: string;
  mac_address: string | null;
  device_type: string;
  registration_status: DeviceStatus;
  created_at: string;
  updated_at: string;
}

export interface NetworkSession {
  id: number;
  acct_session_id: string;
  user_id: number;
  device_id: number | null;
  start_time: string;
  end_time: string | null;
  session_status: SessionStatus;
  access_type: string;
  ip_address: string | null;
}

export interface IPAssignment {
  id: number;
  session_id: number;
  ip_address: string;
  address_family: string;
  assigned_at: string;
  released_at: string | null;
  assignment_status: AssignmentStatus;
}

export interface DashboardStats {
  total_users: number;
  student_count: number;
  faculty_count: number;
  guest_count: number;
  active_accounts: number;
  registered_devices: number;
  active_sessions: number;
  pending_registrations: number;
}
