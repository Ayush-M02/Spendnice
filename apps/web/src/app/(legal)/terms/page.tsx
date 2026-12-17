import type { Metadata } from 'next';

export const metadata: Metadata = { title: 'Terms' };

export default function TermsPage() {
  return (
    <>
      <h1 className="text-page-title">Terms</h1>
      <p>
        These are the rules for using Spendnice. By creating an account you agree to them and to the
        Privacy Policy.
      </p>

      <h2>What Spendnice does</h2>
      <p>
        Spendnice helps you record income and expenses, read your own bank statements, set budgets
        and see where your money goes. It cannot move money, and it never asks for your bank login.
      </p>

      <h2>It is not financial advice</h2>
      <p>
        Budget alerts, emergency fund figures and other results are sums based on what you enter.
        They are not financial, tax or investment advice.
      </p>

      <h2>Your account</h2>
      <ul>
        <li>Give your own name and an email address that you control.</li>
        <li>Keep your password to yourself, and tell us if someone else may have used it.</li>
        <li>Use one account per person.</li>
      </ul>

      <h2>Your statements and data</h2>
      <ul>
        <li>Your data stays yours. We use it only to run Spendnice for you.</li>
        <li>Upload only statements for accounts that belong to you.</li>
        <li>
          Reading a statement can go wrong, so check the transactions before you save them. If they
          differ from your bank’s records, trust the bank.
        </li>
      </ul>

      <h2>What you must not do</h2>
      <ul>
        <li>Try to see another person’s data, or break or overload the service.</li>
        <li>Upload harmful files, or use Spendnice for anything illegal.</li>
      </ul>

      <h2>Ending your account</h2>
      <p>
        You can delete your account in Settings at any time. We may suspend an account that breaks
        these rules, and will tell you why unless the law stops us.
      </p>

      <h2>If something goes wrong</h2>
      <p>
        We work to keep Spendnice running and correct, but cannot promise that it always will be.
        [Limits on liability: to be written by the lawyer.]
      </p>

      <h2>Law, changes and contact</h2>
      <p>
        Indian law applies to these terms. We will email you before a change that affects you takes
        effect. [Company name, address, courts and support email: to be added.]
      </p>
    </>
  );
}
