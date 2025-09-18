import { createSlice, PayloadAction } from "@reduxjs/toolkit";

export interface UserState {
    githubLoggedIn: boolean;
    trelloLoggedIn: boolean;
    githubUser?: {
        id?: string | null;
        name: string;
        username: string;
        email: string | null;
    };
    trelloUser?: {
        id?: string | null;
        name: string;
        username: string;
        email: string | null;
    };
    selectedRepository?: {
        id: string;
        name: string;
        url: string;
    };
    selectedBoard?: {
        id: string;
        name: string;
        url: string;
    };
    error?: string;
}

const initialState: UserState = {
    githubLoggedIn: false,
    trelloLoggedIn: false,
    githubUser: undefined,
    trelloUser: undefined,
    selectedRepository: undefined,
    selectedBoard: undefined,
    error: undefined,
};

export const userSlice = createSlice({
    name: 'user',
    initialState,
    reducers: {
        setGitHubLoggedIn: (state, action: PayloadAction<boolean>) => {
            state.githubLoggedIn = action.payload;
        },
        setTrelloLoggedIn: (state, action: PayloadAction<boolean>) => {
            state.trelloLoggedIn = action.payload;
        },
        setGitHubUser: (state, action: PayloadAction<UserState["githubUser"]>) => {
            state.githubUser = action.payload;
        },
        setTrelloUser: (state, action: PayloadAction<UserState["trelloUser"]>) => {
            state.trelloUser = action.payload;
        },
        setGitHubUserId: (state, action: PayloadAction<string>) => {
            if (state.githubUser) {
                state.githubUser.id = action.payload;
            } else {
                state.githubUser = { 
                    id: action.payload, 
                    name: "", 
                    username: "", 
                    email: null 
                };
            }
        },
        setTrelloUserId: (state, action: PayloadAction<string>) => {
            if (state.trelloUser) {
                state.trelloUser.id = action.payload;
            } else {
                state.trelloUser = {
                    id: action.payload,
                    name: "",
                    username: "",
                    email: null
                };
            }
        },
        setSelectedRepository: (state, action: PayloadAction<UserState["selectedRepository"]>) => {
            state.selectedRepository = action.payload;
        },
        setSelectedBoard: (state, action: PayloadAction<UserState["selectedBoard"]>) => {
            state.selectedBoard = action.payload;
        },

        // Set error message
        setError: (state, action: PayloadAction<string>) => {
            state.error = action.payload;
        },
    },
});

export const { setGitHubUserId, setTrelloUserId, setGitHubLoggedIn, setTrelloLoggedIn, setGitHubUser, setTrelloUser, setSelectedRepository, setSelectedBoard, setError } = userSlice.actions;
export default userSlice.reducer;