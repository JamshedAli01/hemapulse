import { useCallback, useEffect, useState } from 'react';
import {
  Activity,
  Building2,
  Droplet,
  Download,
  HeartPulse,
  ShieldCheck,
  Users,
  Bell,
} from 'lucide-react';
import { Alert, AlertDescription } from '../components/ui/Alert';
import { Button } from '../components/ui/Button';
import { Card, CardContent, CardHeader, CardTitle } from '../components/ui/Card';
import { Input } from '../components/ui/Input';
import { Spinner } from '../components/ui/Spinner';
import { adminService } from '../services/adminService';
import { handleApiError } from '../services/apiClient';

type Tab = 'overview' | 'users' | 'donors' | 'requests' | 'hospitals' | 'matches' | 'donations' | 'notifications' | 'ai' | 'reports' | 'audit';

interface Summary {
  [key: string]: number;
}

export default function AdminDashboard() {
  const [tab, setTab] = useState<Tab>('overview');
  const [summary, setSummary] = useState<Summary>({});
  const [rows, setRows] = useState<any[]>([]);
  const [usersMeta, setUsersMeta] = useState<{ total: number }>({ total: 0 });
  const [search, setSearch] = useState('');
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  const load = useCallback(async (activeTab: Tab = tab) => {
    setLoading(true);
    setError('');
    try {
      if (activeTab === 'overview') setSummary(await adminService.summary());
      if (activeTab === 'users') {
        const result = await adminService.users(search ? { search } : undefined);
        setUsersMeta({ total: result.total });
        setRows(result.items);
      }
      if (activeTab === 'donors') setRows(await adminService.donors(search ? { search } : undefined));
      if (activeTab === 'requests') setRows(await adminService.requests(search ? { search } : undefined));
      if (activeTab === 'hospitals') setRows(await adminService.hospitals(search));
      if (activeTab === 'matches') setRows((await adminService.matches()).items);
      if (activeTab === 'donations') setRows(await adminService.donations());
      if (activeTab === 'notifications') setRows(await adminService.notifications());
      if (activeTab === 'ai') setRows(await adminService.aiAnalyses());
      if (activeTab === 'reports') setSummary(await adminService.reports());
      if (activeTab === 'audit') setRows((await adminService.audit()).items);
    } catch (err) {
      setError(handleApiError(err));
    } finally {
      setLoading(false);
    }
  }, [search, tab]);

  useEffect(() => {
    load(tab);
  }, [tab]); // Search is applied explicitly with the search button.

  const tabs: { id: Tab; label: string }[] = [
    { id: 'overview', label: 'Overview' },
    { id: 'users', label: 'Users' },
    { id: 'donors', label: 'Donors' },
    { id: 'requests', label: 'Requests' },
    { id: 'hospitals', label: 'Hospitals' },
    { id: 'matches', label: 'Matches' },
    { id: 'donations', label: 'Donations' },
    { id: 'notifications', label: 'Notifications' },
    { id: 'ai', label: 'AI Analysis' },
    { id: 'reports', label: 'Reports' },
    { id: 'audit', label: 'Audit Logs' },
  ];

  const updateUser = async (id: number, data: Record<string, unknown>) => {
    await adminService.updateUser(id, data);
    await load('users');
  };

  const exportCsv = async () => {
    const blob = await adminService.exportUsersCsv();
    const url = URL.createObjectURL(blob);
    const anchor = document.createElement('a');
    anchor.href = url;
    anchor.download = 'hemapulse-users.csv';
    anchor.click();
    URL.revokeObjectURL(url);
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <h1 className="flex items-center gap-2 text-3xl font-bold tracking-tight">
            <ShieldCheck className="h-7 w-7 text-primary" /> Super Admin
          </h1>
          <p className="text-muted-foreground">Authorized HemaPulse network administration.</p>
        </div>
        {tab === 'users' && (
          <Button variant="outline" onClick={exportCsv}><Download className="mr-2 h-4 w-4" />Export CSV</Button>
        )}
      </div>

      <div className="flex gap-2 overflow-x-auto border-b pb-2">
        {tabs.map((item) => (
          <button
            key={item.id}
            onClick={() => setTab(item.id)}
            className={`whitespace-nowrap rounded-md px-3 py-2 text-sm font-medium ${tab === item.id ? 'bg-primary text-primary-foreground' : 'text-muted-foreground hover:bg-muted'}`}
          >
            {item.label}
          </button>
        ))}
      </div>

      {['users', 'donors', 'requests', 'hospitals'].includes(tab) && (
        <div className="flex gap-2">
          <Input value={search} onChange={(event) => setSearch(event.target.value)} placeholder="Search..." />
          <Button onClick={() => load(tab)}>Search</Button>
        </div>
      )}

      {error && <Alert variant="destructive"><AlertDescription>{error}</AlertDescription></Alert>}
      {loading ? (
        <div className="flex min-h-40 items-center justify-center"><Spinner size="lg" /></div>
      ) : (
        <>
          {tab === 'overview' && <Overview summary={summary} />}
          {tab === 'users' && (
            <Card>
              <CardHeader><CardTitle>Users ({usersMeta.total})</CardTitle></CardHeader>
              <CardContent className="space-y-2">
                {rows.map((row) => (
                  <div key={row.id} className="flex flex-col gap-3 rounded-md border p-3 sm:flex-row sm:items-center sm:justify-between">
                    <div><p className="font-medium">{row.name}</p><p className="text-xs text-muted-foreground">{row.email} · {row.role} · {row.is_active ? 'Active' : 'Suspended'}</p></div>
                    <div className="flex gap-2">
                      {row.role !== 'ADMIN' && <Button size="sm" variant="outline" onClick={() => updateUser(row.id, { role: 'ADMIN' })}>Promote</Button>}
                      <Button size="sm" variant={row.is_active ? 'destructive' : 'outline'} onClick={() => updateUser(row.id, { is_active: !row.is_active })}>
                        {row.is_active ? 'Suspend' : 'Activate'}
                      </Button>
                    </div>
                  </div>
                ))}
              </CardContent>
            </Card>
          )}
          {tab === 'donors' && <SimpleTable title="Donor profiles" rows={rows} fields={['name', 'email', 'blood_group', 'city', 'is_available', 'is_eligible']} />}
          {tab === 'requests' && (
            <SimpleTable
              title="Blood requests"
              rows={rows}
              fields={['id', 'hospital', 'blood_group', 'units_required', 'status', 'urgency', 'verified']}
              actions={(row) => (
                <div className="flex gap-2">
                  {!row.verified && <Button size="sm" variant="outline" onClick={async () => { await adminService.verifyRequest(row.id); await load('requests'); }}>Verify</Button>}
                  {row.status !== 'CANCELLED' && <Button size="sm" variant="destructive" onClick={async () => { await adminService.cancelRequest(row.id); await load('requests'); }}>Cancel</Button>}
                </div>
              )}
            />
          )}
          {tab === 'hospitals' && <SimpleTable title="Hospitals" rows={rows} fields={['name', 'city', 'address', 'phone', 'request_count']} />}
          {tab === 'matches' && (
            <SimpleTable title="Donor matches" rows={rows} fields={['id', 'request_id', 'donor_name', 'blood_group', 'distance_km', 'total_score', 'response']} />
          )}
          {tab === 'donations' && <SimpleTable title="Donation records" rows={rows} fields={['id', 'request_id', 'donor_name', 'units', 'status', 'confirmation_method', 'qr_used']} />}
          {tab === 'notifications' && <SimpleTable title="Notification history" rows={rows} fields={['id', 'recipient_user_id', 'channel', 'status', 'title', 'failure_reason']} />}
          {tab === 'ai' && <SimpleTable title="AI request analyses" rows={rows} fields={['request_id', 'urgency', 'summary', 'is_duplicate', 'duplicate_confidence', 'ai_provider']} />}
          {tab === 'reports' && <Reports summary={summary} />}
          {tab === 'audit' && <SimpleTable title="Immutable audit history" rows={rows} fields={['id', 'administrator_email', 'action', 'entity_type', 'entity_id', 'request_method', 'request_path', 'created_at']} />}
        </>
      )}
    </div>
  );
}

function Overview({ summary }: { summary: Summary }) {
  const cards = [
    ['Total users', 'total_users', Users],
    ['Donors', 'total_donors', HeartPulse],
    ['Requesters', 'total_requesters', Users],
    ['Hospitals', 'total_hospitals', Building2],
    ['Blood requests', 'total_blood_requests', Droplet],
    ['Pending requests', 'pending_blood_requests', Activity],
    ['Verified requests', 'verified_requests', ShieldCheck],
    ['Fulfilled', 'fulfilled_requests', Droplet],
    ['Available donors', 'available_donors', HeartPulse],
    ['Donations', 'total_donations', HeartPulse],
    ['Active matches', 'active_donor_matches', Activity],
    ['Pending notifications', 'pending_notifications', Bell],
  ] as const;
  return (
    <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4">
      {cards.map(([title, key, Icon]) => (
        <Card key={key}><CardHeader className="pb-2"><CardTitle className="flex items-center gap-2 text-sm text-muted-foreground"><Icon className="h-4 w-4" />{title}</CardTitle></CardHeader><CardContent><p className="text-3xl font-bold">{summary[key] ?? 0}</p></CardContent></Card>
      ))}
    </div>
  );
}

function SimpleTable({ title, rows, fields, actions }: { title: string; rows: any[]; fields: string[]; actions?: (row: any) => React.ReactNode }) {
  return (
    <Card>
      <CardHeader><CardTitle>{title}</CardTitle></CardHeader>
      <CardContent className="overflow-x-auto">
        {rows.length === 0 ? <p className="py-8 text-center text-sm text-muted-foreground">No records found.</p> : (
          <table className="w-full text-left text-sm">
            <thead><tr className="border-b">{fields.map((field) => <th key={field} className="px-3 py-2 font-medium capitalize">{field.replace(/_/g, ' ')}</th>)}{actions && <th className="px-3 py-2">Actions</th>}</tr></thead>
            <tbody>{rows.map((row, index) => (
              <tr key={row.id ?? index} className="border-b last:border-0">
                {fields.map((field) => <td key={field} className="max-w-xs px-3 py-3 align-top">{String(row[field] ?? '—')}</td>)}
                {actions && <td className="px-3 py-3">{actions(row)}</td>}
              </tr>
            ))}</tbody>
          </table>
        )}
      </CardContent>
    </Card>
  );
}

function Reports({ summary }: { summary: Summary }) {
  return (
    <div className="grid gap-4 md:grid-cols-2">
      <Card><CardHeader><CardTitle>Donor distribution</CardTitle></CardHeader><CardContent><pre className="overflow-auto text-xs">{JSON.stringify(summary.donor_blood_groups ?? [], null, 2)}</pre></CardContent></Card>
      <Card><CardHeader><CardTitle>Request statuses</CardTitle></CardHeader><CardContent><pre className="overflow-auto text-xs">{JSON.stringify(summary.request_statuses ?? [], null, 2)}</pre></CardContent></Card>
      <Card><CardHeader><CardTitle>Urgency distribution</CardTitle></CardHeader><CardContent><pre className="overflow-auto text-xs">{JSON.stringify(summary.request_urgency ?? [], null, 2)}</pre></CardContent></Card>
      <Card><CardHeader><CardTitle>Donation statistics</CardTitle></CardHeader><CardContent><pre className="overflow-auto text-xs">{JSON.stringify(summary.donation_statistics ?? {}, null, 2)}</pre></CardContent></Card>
      <Card><CardHeader><CardTitle>Fulfillment rate</CardTitle></CardHeader><CardContent><p className="text-3xl font-bold">{summary.fulfillment_rate ?? 0}%</p></CardContent></Card>
      <Card><CardHeader><CardTitle>Hospital activity</CardTitle></CardHeader><CardContent><pre className="overflow-auto text-xs">{JSON.stringify(summary.hospital_activity ?? [], null, 2)}</pre></CardContent></Card>
    </div>
  );
}
