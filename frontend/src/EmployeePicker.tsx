import type { AccountInfo, IPublicClientApplication } from "@azure/msal-browser";
import { useEmployeeDirectory, type DirectoryEmployee } from "./employeeDirectory";

export type { DirectoryEmployee } from "./employeeDirectory";

export default function EmployeePicker({ instance, account, value, onChange }: {
  instance: IPublicClientApplication;
  account: AccountInfo;
  value: string;
  onChange: (employee: DirectoryEmployee | null) => void;
}) {
  const { employees, loading, error } = useEmployeeDirectory(instance, account);

  return <label>Employee name
    <select required value={value} disabled={loading || Boolean(error)} onChange={event => onChange(employees.find(person => person.id === event.target.value) ?? null)}>
      <option value="">{loading ? "Loading Office 365 employees…" : error ? "Employee directory unavailable" : "Select employee"}</option>
      {employees.map(person => <option key={person.id} value={person.id}>{person.name}</option>)}
    </select>
    {error && <small className="error-text">{error}</small>}
  </label>;
}
