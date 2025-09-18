import { Box, Button, Card, CardContent, Sheet, Tooltip, Typography } from "@mui/joy";
import { useEffect } from "react";
import { useDispatch, useSelector } from "react-redux";
import { useNavigate, useSearchParams } from "react-router-dom";
import { RootState } from "../store/store";
import { setGitHubLoggedIn, setGitHubUser, setTrelloLoggedIn, setTrelloUser } from "../store/userSlice";
import ArrowForwardIcon from '@mui/icons-material/ArrowForward';
import GitHubLogo from "../assets/GitHub_Logo.png";
import TrelloLogo from "../assets/trello-logo-gradient-blue@2xedit.png";
import { TopBar } from "../components/TopBar";

export default function Login() {
    const [searchParams] = useSearchParams();
    const provider = searchParams.get("provider"); // "github" or "trello"
    const status = searchParams.get("status"); // "success" or "failure"
    const user_id = searchParams.get("user_id");
    const error = searchParams.get("error");

    const backendURL = import.meta.env.VITE_BACKEND_URL; // Production URL
    // const backendURL = "http://127.0.0.1:5000"; // Local development URL
    // const frontendURL = import.meta.env.VITE_FRONTEND_URL;

    const user = useSelector((state: RootState) => state.user);
    const dispatch = useDispatch();
    const navigate = useNavigate();

    const fetchUserInfo = async (provider: "github" | "trello") => {
        try {
            const response = await fetch(`${backendURL}/${provider}/user`, {
                method: "GET",
                headers: {
                    "Content-Type": "application/json",
                    "user-id": String(user_id), // Convert user_id to a string
                },
            });

            // TODO: Show error message if response is not ok
            if (!response.ok) throw new Error(`Failed to fetch ${provider} user info`);

            const userInfo = await response.json();
            if (provider === "github") {
                dispatch(setGitHubUser({ id: user_id, name: userInfo[0], username: userInfo[1], email: userInfo[2] }));
            } else {
                dispatch(setTrelloUser({ id: user_id, name: userInfo[0], username: userInfo[1], email: userInfo[2] }));
            }
        } catch (err) {
            // TODO: Set error and show on UI
            console.error(err);
        }
    };

    const handleGitHubLogin = () => {
        window.location.href = `${backendURL}/github/login`;
    };

    const handleTrelloLogin = () => {
        window.location.href = `${backendURL}/trello/login`;
    };

    const handleLogout = (account: "github" | "trello") => {
        if (account === "github") {
            dispatch(setGitHubUser(undefined));
            dispatch(setGitHubLoggedIn(false));
        } else {
            dispatch(setTrelloUser(undefined));
            dispatch(setTrelloLoggedIn(false));
        }
    };

    const handleNext = () => {
        navigate("/select");
    }

    useEffect(() => {
        document.title = "LinkLoop - Login";

        console.log("VITE_BACKEND_URL:", import.meta.env.VITE_BACKEND_URL);
        console.log("BACKEND_URL:", backendURL);
    }, []);


    useEffect(() => {
        if (provider === "github" && status === "success") {
            dispatch(setGitHubLoggedIn(true));
            fetchUserInfo("github");
        } else if (provider === "trello" && status === "success") {
            dispatch(setTrelloLoggedIn(true));
            fetchUserInfo("trello");
        } else if (status === "failure") {
            alert(error);
        }
    }, [provider, status, user_id, error, dispatch]);

    const bothLoggedIn = user.githubLoggedIn || user.trelloLoggedIn;

    return (
        <Sheet>
            {/* App Header */}
            <TopBar />

            <Sheet
                sx={{
                    display: "flex",
                    flexDirection: "column",
                    alignItems: "center",
                    bgcolor: "neutral.100",
                    textAlign: "center",
                    pt: "calc(56px + 4rem)",
                    boxSizing: "border-box",
                    minHeight: "100vh",
                }}
            >
                {/* Explanatory Text */}
                <Typography level="body-lg" sx={{ maxWidth: 800, mb: 2 }}>
                    Please log in with both your GitHub and Trello accounts.
                    These will be securely linked together so your tasks and repositories stay in sync within Linkloop.
                </Typography>

                {/* Confirmation Title */}
                {(user.trelloLoggedIn || user.githubLoggedIn) && (
                    <Typography level="h2" sx={{ my: 2, }}>
                        Kindly confirm your details:
                    </Typography>
                )}

                {/* Cards Section */}
                <Box
                    sx={{
                        display: 'flex',
                        flexWrap: 'wrap',
                        justifyContent: 'center',
                        alignItems: 'flex-start',
                        gap: 3,
                        mb: 4,
                        width: '100%',
                        mt: bothLoggedIn ? 0 : 9,
                    }}
                >
                    {/* GitHub Card */}
                    <Card variant="outlined" sx={{ width: 320, p: 3 }}>
                        <CardContent sx={{
                            display: "flex",
                            flexDirection: "column",
                            alignItems: "flex-start",
                            gap: 1.5,
                        }}>
                            <Tooltip title="Visit GitHub" >
                                <Button
                                    variant="plain"
                                    onClick={() => window.open("https://github.com", "_blank")}
                                    sx={{ p: 0, mb: 4.5, alignSelf: 'center' }}
                                >
                                    <img
                                        src={GitHubLogo}
                                        alt="GitHub Logo"
                                        style={{
                                            height: 80,
                                            cursor: 'pointer',
                                        }}
                                    />
                                </Button>
                            </Tooltip>

                            {user.githubLoggedIn ? (
                                < >
                                    <Typography>
                                        <strong>Name:</strong> {user.githubUser?.name || "Loading..."}
                                    </Typography>
                                    <Typography>
                                        <strong>Email:</strong> {user.githubUser?.email || "Loading..."}
                                    </Typography>
                                    <Typography>
                                        <strong>Username:</strong> {user.githubUser?.username || "Loading..."}
                                    </Typography>

                                    <Button
                                        variant="soft"
                                        color="warning"
                                        onClick={() => handleLogout("github")}
                                        sx={{ alignSelf: 'center' }}
                                    >
                                        Change Account
                                    </Button>
                                </>
                            ) : (
                                <Button
                                    variant="solid"
                                    color="primary"
                                    onClick={handleGitHubLogin}
                                    sx={{ alignSelf: 'center' }}
                                >
                                    Login with GitHub
                                </Button>
                            )}
                        </CardContent>
                    </Card>

                    {/* Trello Card */}
                    <Card variant="outlined" sx={{ width: 320, p: 3 }}>
                        <CardContent sx={{
                            display: "flex",
                            flexDirection: "column",
                            alignItems: "flex-start",
                            gap: 1.5
                        }}>
                            <Tooltip title="Visit Trello" >
                                <Button
                                    variant="plain"
                                    onClick={() => window.open("https://trello.com", "_blank")}
                                    sx={{ p: 0, mb: 4.5, alignSelf: 'center' }}
                                >
                                    <img
                                        src={TrelloLogo}
                                        alt="Trello Logo"
                                        style={{
                                            height: 80,
                                            cursor: "pointer",
                                        }}
                                    />
                                </Button>
                            </Tooltip>

                            {user.trelloLoggedIn ? (
                                <>
                                    <Typography>
                                        <strong>Name:</strong> {user.trelloUser?.name || "Loading..."}
                                    </Typography>
                                    <Typography>
                                        <strong>Email:</strong> {user.trelloUser?.email || "Loading..."}
                                    </Typography>
                                    <Typography>
                                        <strong>Username:</strong> {user.trelloUser?.username || "Loading..."}
                                    </Typography>

                                    <Button
                                        variant="soft"
                                        color="warning"
                                        onClick={() => handleLogout("trello")}
                                        sx={{ alignSelf: 'center' }}
                                    >
                                        Change Account
                                    </Button>
                                </>
                            ) : (
                                <Button
                                    variant="solid"
                                    color="primary"
                                    onClick={handleTrelloLogin}
                                    sx={{ alignSelf: 'center' }}
                                >
                                    Login with Trello
                                </Button>
                            )}
                        </CardContent>
                    </Card>

                </Box>

                {/* Bottom Section */}
                {(user.githubLoggedIn && user.trelloLoggedIn) && (
                    <Typography level="body-md" textAlign="center" sx={{ mb: 1 }}>
                        These accounts will be the ones linked together
                    </Typography>
                )}

                {(user.githubLoggedIn && user.trelloLoggedIn) && (
                    <Button
                        variant="solid"
                        color="primary"
                        endDecorator={<ArrowForwardIcon />}
                        sx={{ mt: 1 }}
                        onClick={handleNext}
                    >
                        Next
                    </Button>
                )}
            </Sheet>
        </Sheet>
    );
}
