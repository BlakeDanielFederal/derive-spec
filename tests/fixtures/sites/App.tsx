export function App({ user }: Props) {
  if (!user) {
    return <Login />;
  }
  return <div>{user.admin ? <Admin /> : <Home />}</div>;
}
