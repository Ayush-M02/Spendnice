import type { Metadata } from 'next';

export const metadata: Metadata = { title: 'Privacy Policy' };

export default function PrivacyPage() {
  return (
    <>
      <h1 className="text-page-title">Privacy Policy</h1>
      <p>
        What we keep about you, why, and what you can do about it. We collect what Spendnice needs
        to work, and nothing to sell.
      </p>

      <h2>What we keep</h2>
      <ul>
        <li>
          <strong>Your account:</strong> name, email and password. The password is stored scrambled,
          so nobody here can read it.
        </li>
        <li>
          <strong>Details you choose to add:</strong> phone number, city, photo and what best
          describes you.
        </li>
        <li>
          <strong>Your money records:</strong> transactions, budgets and emergency fund details.
        </li>
        <li>
          <strong>Security records:</strong> sign-ins and password changes, your browser’s name and
          a scrambled form of your internet address, for one year.
        </li>
      </ul>

      <h2>Bank statements</h2>
      <p>
        We read a statement once to find its transactions, then delete the file. We never keep the
        password of a protected PDF, and never ask for your bank login.
      </p>

      <h2>How we use it</h2>
      <p>
        To run Spendnice for you, keep your account safe and send the emails you need or choose. We
        do not sell your data, show ads or track you across other sites.
      </p>

      <h2>Who else is involved</h2>
      <ul>
        <li>
          Companies that host Spendnice and deliver its emails, only to do that work. [Names and
          countries: to be added.]
        </li>
        <li>
          When you choose a password, we check it against known data breaches using Have I Been
          Pwned. It receives five characters of a code made from the password, never the password or
          your email.
        </li>
      </ul>

      <h2>Cookies</h2>
      <p>
        Two, both needed for the app to work: one keeps you signed in, the other remembers your
        light or dark theme.
      </p>

      <h2>Your choices</h2>
      <p>
        You can see, correct and export your data, and delete your account, in Settings. Deletion
        finishes within 24 hours. Encrypted backups are gone within 30 days. You can also withdraw
        your consent at any time by deleting your account.
      </p>

      <h2>Contact</h2>
      <p>
        [Name and email of the person who answers privacy questions and complaints: to be added. You
        can also complain to the Data Protection Board of India.]
      </p>
    </>
  );
}
