import { Button, Stack } from '@mui/joy';
import React from 'react';
import LinkloopLogo from "../assets/Linkloop Logo 1024 x 317.png";
import { useLocation, useNavigate } from 'react-router-dom';


const TopBar: React.FC = () => {
    const location = useLocation();
    const navigate = useNavigate();

    const isDashboardPage = location.pathname === '/dashboard';

    return (
        <Stack
            direction="row"
            sx={{
                width: "100%",
                py: 1,
                px: 2,
                alignItems: "center",
                justifyContent: "space-between ",
                boxSizing: "border-box",
                bgcolor: "background.body",
                position: "fixed",
                top: 0,
                zIndex: 1000,
                boxShadow: "sm",
            }}
        >

            <Button
                onClick={() => navigate("/")}
                variant="plain"
                sx={{
                    p: 0,
                }}
            >
                <img
                    src={LinkloopLogo}
                    alt="Linkloop Logo"
                    style={{
                        height: 56,
                        width: 'auto',
                        cursor: 'pointer',
                    }}
                />
            </Button>
            <Button
                onClick={() =>
                    navigate(isDashboardPage ? "/select" : "/dashboard")
                }
            >
                {isDashboardPage ? "Add New Link" : "Dashboard"}
            </Button>
        </Stack>
    );
};

export { TopBar };
