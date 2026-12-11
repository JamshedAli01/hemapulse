import { ArrowDown, ArrowRight, Activity, Droplet, HeartHandshake, ShieldCheck } from 'lucide-react';
import { Link } from 'react-router-dom';
import { useAuth } from '../contexts/AuthContext';
import { UserRole } from '../types/auth';

const requestCompatibility = [
  { recipient: 'O−', donors: 'O−' },
  { recipient: 'O+', donors: 'O−, O+' },
  { recipient: 'A−', donors: 'O−, A−' },
  { recipient: 'A+', donors: 'O−, O+, A−, A+' },
  { recipient: 'B−', donors: 'O−, B−' },
  { recipient: 'B+', donors: 'O−, O+, B−, B+' },
  { recipient: 'AB−', donors: 'O−, A−, B−, AB−' },
  { recipient: 'AB+', donors: 'All blood groups' },
];

const workflow = [
  {
    step: '01',
    title: 'Share the need',
    description: 'Create a request with the required blood group, location, urgency, and timing.',
  },
  {
    step: '02',
    title: 'Find compatible donors',
    description: 'The matching workflow considers blood-group compatibility and donor availability.',
  },
  {
    step: '03',
    title: 'Coordinate a response',
    description: 'Compatible donors can receive an in-app notification and respond to the request.',
  },
];

export default function Home() {
  const { user } = useAuth();
  const canCreateRequest = user?.role === UserRole.REQUESTER || user?.role === UserRole.ADMIN;
  const requestHref = canCreateRequest || !user ? '/requests/new' : '/requests';

  return (
    <div className="overflow-hidden bg-background text-foreground">
      <section className="border-b border-border" aria-labelledby="hero-heading">
        <div className="mx-auto grid max-w-7xl items-center gap-10 px-4 py-12 sm:px-6 sm:py-16 lg:grid-cols-[1.05fr_0.95fr] lg:gap-16 lg:px-8 lg:py-20">
          <div className="max-w-2xl">
            <p className="inline-flex items-center gap-2 text-sm font-semibold tracking-wide text-secondary-foreground">
              <span className="h-2 w-2 rounded-full bg-primary" aria-hidden="true" />
              A blood request and donor coordination network
            </p>
            <h1 id="hero-heading" className="mt-5 text-4xl font-semibold leading-[1.1] tracking-tight text-foreground sm:text-5xl lg:text-6xl">
              When blood is needed, <span className="text-primary">make the next connection count.</span>
            </h1>
            <p className="mt-6 max-w-xl text-lg leading-8 text-muted-foreground">
              HemaPulse brings blood requests and compatible donors into one clear coordination workflow—so people can act with better information and less friction.
            </p>
            <div className="mt-8 flex flex-col gap-3 sm:flex-row">
              <Link
                to={requestHref}
                className="inline-flex min-h-12 items-center justify-center gap-2 rounded-md bg-primary px-6 py-3 text-sm font-semibold text-primary-foreground transition-colors hover:bg-primary-hover focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2 focus-visible:ring-offset-background"
              >
                Request Blood <ArrowRight className="h-4 w-4" aria-hidden="true" />
              </Link>
              <Link
                to="/register"
                className="inline-flex min-h-12 items-center justify-center rounded-md border border-border bg-surface px-6 py-3 text-sm font-semibold text-foreground transition-colors hover:border-primary hover:text-primary focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2 focus-visible:ring-offset-background"
              >
                Become a Donor
              </Link>
            </div>
            <p className="mt-4 text-sm text-muted-foreground">
              For urgent medical needs, contact a healthcare provider or emergency service directly.
            </p>
          </div>

          <figure className="relative min-h-[300px] overflow-hidden bg-muted sm:min-h-[420px]">
            <img
              src="https://images.unsplash.com/photo-1615461066841-6116e61058f4?auto=format&fit=crop&w=1400&q=85"
              alt="A healthcare professional prepares a blood donation"
              className="absolute inset-0 h-full w-full object-cover"
            />
            <div className="absolute inset-0 bg-gradient-to-t from-slate-950/75 via-slate-950/10 to-transparent" aria-hidden="true" />
            <figcaption className="absolute inset-x-0 bottom-0 p-6 text-white sm:p-8">
              <span className="inline-flex items-center gap-2 text-sm font-medium text-white/85">
                <Activity className="h-4 w-4" aria-hidden="true" />
                Better coordination, together
              </span>
              <p className="mt-2 max-w-md text-2xl font-semibold leading-tight sm:text-3xl">
                A thoughtful connection between a request and a willing donor.
              </p>
            </figcaption>
          </figure>
        </div>
      </section>

      <section className="border-b border-border bg-surface" aria-label="Platform capabilities">
        <div className="mx-auto grid max-w-7xl divide-y divide-border px-4 sm:px-6 md:grid-cols-3 md:divide-x md:divide-y-0 lg:px-8">
          <div className="flex items-start gap-4 py-6 md:px-6 md:first:pl-0">
            <Droplet className="mt-1 h-5 w-5 shrink-0 text-primary" aria-hidden="true" />
            <div><h2 className="font-semibold">Clear requests</h2><p className="mt-1 text-sm leading-6 text-muted-foreground">Keep blood group, urgency, location, and timing together.</p></div>
          </div>
          <div className="flex items-start gap-4 py-6 md:px-6">
            <ShieldCheck className="mt-1 h-5 w-5 shrink-0 text-secondary-foreground" aria-hidden="true" />
            <div><h2 className="font-semibold">Compatibility-aware</h2><p className="mt-1 text-sm leading-6 text-muted-foreground">Use blood-group compatibility as one part of donor matching.</p></div>
          </div>
          <div className="flex items-start gap-4 py-6 md:px-6 md:last:pr-0">
            <HeartHandshake className="mt-1 h-5 w-5 shrink-0 text-primary" aria-hidden="true" />
            <div><h2 className="font-semibold">Donor responses</h2><p className="mt-1 text-sm leading-6 text-muted-foreground">Coordinate requests and responses through the platform.</p></div>
          </div>
        </div>
      </section>

      <section id="how-it-works" className="scroll-mt-24" aria-labelledby="how-heading">
        <div className="mx-auto max-w-7xl px-4 py-16 sm:px-6 sm:py-20 lg:px-8">
          <div className="max-w-2xl">
            <p className="text-sm font-bold uppercase tracking-[0.14em] text-secondary-foreground">A connected process</p>
            <h2 id="how-heading" className="mt-3 text-3xl font-semibold tracking-tight sm:text-4xl">How HemaPulse works</h2>
            <p className="mt-4 text-lg leading-8 text-muted-foreground">A simple sequence helps requesters, donors, and participating hospitals coordinate around a blood need.</p>
          </div>
          <div className="mt-10 grid gap-8 md:grid-cols-3 md:gap-10">
            {workflow.map((item) => (
              <article key={item.step} className="border-t-2 border-primary pt-5">
                <p className="text-sm font-bold tracking-widest text-primary">{item.step}</p>
                <h3 className="mt-5 text-xl font-semibold">{item.title}</h3>
                <p className="mt-3 leading-7 text-muted-foreground">{item.description}</p>
              </article>
            ))}
          </div>
          <a href="#compatibility" className="mt-8 inline-flex items-center gap-2 text-sm font-semibold text-secondary-foreground hover:text-primary">
            Review blood-group compatibility <ArrowDown className="h-4 w-4" aria-hidden="true" />
          </a>
        </div>
      </section>

      <section id="compatibility" className="scroll-mt-24 border-y border-border bg-surface" aria-labelledby="compatibility-heading">
        <div className="mx-auto grid max-w-7xl gap-10 px-4 py-16 sm:px-6 md:grid-cols-[0.8fr_1.2fr] md:items-start lg:px-8">
          <div>
            <p className="text-sm font-bold uppercase tracking-[0.14em] text-secondary-foreground">A useful reference</p>
            <h2 id="compatibility-heading" className="mt-3 text-3xl font-semibold tracking-tight">Red blood cell compatibility</h2>
            <p className="mt-4 leading-7 text-muted-foreground">
              These general ABO/Rh relationships show which red blood cell donor groups may be compatible with each recipient group.
            </p>
            <p className="mt-4 text-sm leading-6 text-muted-foreground">
              This chart is educational only. Clinical compatibility depends on testing and professional review; always follow the treating healthcare team.
            </p>
          </div>
          <div className="overflow-x-auto border border-border">
            <table className="w-full min-w-[400px] border-collapse text-left text-sm">
              <caption className="sr-only">Potential red blood cell donor groups for each recipient group</caption>
              <thead className="bg-muted text-foreground">
                <tr>
                  <th scope="col" className="px-4 py-3 font-semibold">Recipient</th>
                  <th scope="col" className="px-4 py-3 font-semibold">Potential donor groups</th>
                </tr>
              </thead>
              <tbody>
                {requestCompatibility.map((row) => (
                  <tr key={row.recipient} className="border-t border-border odd:bg-background">
                    <th scope="row" className="px-4 py-3 font-semibold text-primary">{row.recipient}</th>
                    <td className="px-4 py-3 text-foreground">{row.donors}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      </section>

      <section className="border-b border-border" aria-labelledby="emergency-heading">
        <div className="mx-auto grid max-w-7xl gap-8 px-4 py-16 sm:px-6 md:grid-cols-[1fr_auto] md:items-center lg:px-8 lg:py-20">
          <div className="max-w-3xl">
            <p className="text-sm font-bold uppercase tracking-[0.14em] text-primary">For requesters and care teams</p>
            <h2 id="emergency-heading" className="mt-3 text-3xl font-semibold tracking-tight sm:text-4xl">Help a blood request reach compatible donors.</h2>
            <p className="mt-4 text-lg leading-8 text-muted-foreground">Create a request with the information donors need to understand where and when help is needed.</p>
          </div>
          <Link to={requestHref} className="inline-flex min-h-12 items-center justify-center gap-2 rounded-md bg-primary px-6 py-3 text-sm font-semibold text-primary-foreground transition-colors hover:bg-primary-hover focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2 focus-visible:ring-offset-background">
            Start a request <ArrowRight className="h-4 w-4" aria-hidden="true" />
          </Link>
        </div>
      </section>

      <section className="bg-background" aria-labelledby="community-heading">
        <div className="mx-auto grid max-w-7xl gap-10 px-4 py-16 sm:px-6 md:grid-cols-2 md:items-center lg:px-8 lg:py-20">
          <div className="max-w-xl">
            <p className="text-sm font-bold uppercase tracking-[0.14em] text-secondary-foreground">Donors make a difference</p>
            <h2 id="community-heading" className="mt-3 text-3xl font-semibold tracking-tight sm:text-4xl">Be ready to respond when you can.</h2>
            <p className="mt-4 text-lg leading-8 text-muted-foreground">Create a donor profile, keep your availability current, and review requests that may match your blood group and location.</p>
            <Link to="/register" className="mt-6 inline-flex min-h-11 items-center gap-2 font-semibold text-primary hover:underline focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring">
              Join as a donor <ArrowRight className="h-4 w-4" aria-hidden="true" />
            </Link>
          </div>
          <div className="border-l-2 border-secondary pl-6 sm:pl-8">
            <p className="text-xl font-medium leading-8 text-foreground sm:text-2xl">
              A coordinated response starts with accurate information and willing people.
            </p>
            <p className="mt-3 text-sm text-muted-foreground">The principle behind the HemaPulse community workflow</p>
          </div>
        </div>
      </section>

      <section id="about" className="scroll-mt-24 border-t border-border bg-surface" aria-labelledby="about-heading">
        <div className="mx-auto max-w-7xl px-4 py-14 sm:px-6 lg:px-8">
          <p className="text-sm font-bold uppercase tracking-[0.14em] text-secondary-foreground">About HemaPulse</p>
          <div className="mt-3 grid gap-5 md:grid-cols-[0.8fr_1.2fr] md:gap-12">
            <h2 id="about-heading" className="text-3xl font-semibold tracking-tight">Technology for a more connected donor network.</h2>
            <p className="max-w-3xl leading-7 text-muted-foreground">
              HemaPulse is a blood emergency and donor coordination platform. It brings request details, compatibility-aware matching, donor responses, and notifications into a shared workflow. It supports coordination—it does not replace medical assessment, blood-bank procedures, or emergency care.
            </p>
          </div>
        </div>
      </section>
    </div>
  );
}
