import React from 'react';
import {
  Box,
  Typography,
  Select,
  Option,
  Button,
  Stack,
  Sheet,
  Alert,
  CircularProgress,
} from '@mui/joy';
import ArrowBackIcon from '@mui/icons-material/ArrowBack';
import ArrowForwardIcon from '@mui/icons-material/ArrowForward';

interface SelectRepoBoardProps {
  githubRepos: { id: string; name: string; url: string }[];
  trelloBoards: { id: string; name: string; url: string }[];
  selectedRepo: { id: string; name: string; url: string } | undefined;
  selectedBoard: { id: string; name: string; url: string } | undefined;
  onRepoChange: (newValue: { id: string; name: string; url: string } | undefined) => void;
  onBoardChange: (newValue: { id: string; name: string; url: string } | undefined) => void;
  onCreateNewRepo: () => void;
  onCreateNewBoard: () => void;
  onBack: () => void;
  onNext: () => void;
  editingRepo: boolean;
  setEditingRepo: React.Dispatch<React.SetStateAction<boolean>>;
  editingBoard: boolean;
  setEditingBoard: React.Dispatch<React.SetStateAction<boolean>>;
  error?: string | null;
  setError: React.Dispatch<React.SetStateAction<string | null>>;
  loadingNext?: boolean;
}

const SelectRepoBoard: React.FC<SelectRepoBoardProps> = ({
  githubRepos,
  trelloBoards,
  selectedRepo,
  selectedBoard,
  onRepoChange,
  onBoardChange,
  onCreateNewRepo,
  onCreateNewBoard,
  onBack,
  onNext,
  editingRepo,
  setEditingRepo,
  editingBoard,
  setEditingBoard,
  error,
  setError,
  loadingNext = false,
}) => {
  return (
    <Sheet
      sx={{
        display: "flex",
        flexDirection: "column",
        justifyContent: "center",
        alignItems: "center",
        bgcolor: "neutral.100",
        textAlign: "center",
        px: 2,
        minHeight: "100vh",
      }}>

      {error && (
        <Alert
          color="danger"
          variant="soft"
          sx={{
            my: 2,
            width: '100%',
            maxWidth: '600px',
            alignItems: 'center',
            justifyContent: 'center',
            whiteSpace: 'pre-line',
          }}
        >
          {error}
        </Alert>
      )}

      <Box sx={{ p: 4 }}>
        <Stack direction="row" spacing={6} justifyContent="center">
          {/* GitHub Section */}
          <Box>
            <Typography level="h1" textAlign="center" mb={2}>GitHub</Typography>

            <Sheet variant="outlined" sx={{ p: 2, mb: 2, borderRadius: '8px' }}>
              {githubRepos.length === 0 ? (
                <Stack
                  direction={"row"}
                  justifyContent="center"
                  alignItems="center"
                  gap={2}
                >
                  <CircularProgress sx={{ margin: 'auto' }} />
                  <Typography textAlign="center" level="body-md">
                    Loading repositories...
                  </Typography>

                </Stack>
              ) : selectedRepo && !editingRepo ? (
                <Sheet
                  sx={{
                    display: 'flex',
                    flexDirection: 'column',
                    justifyContent: 'center',
                    alignItems: 'center',
                    gap: 1,
                    py: 3,
                    px: 3,
                    borderRadius: '8px',
                  }}>
                  <Typography level="body-lg">{selectedRepo.name}</Typography>
                  <Button
                    onClick={() => {
                      setEditingRepo(true)
                      onRepoChange(undefined); // Clearing repo selection
                      setError(null); // Clearing error state
                    }}
                    size="md"
                    variant="outlined"
                    sx={{ mt: 2 }}
                  >
                    Change Repository
                  </Button>
                </Sheet>
              ) : (
                <Select
                  placeholder="Select GitHub Repository"
                  value={editingRepo ? null : selectedRepo?.id ?? null}
                  onChange={(_e, newValue) => {
                    const repo = githubRepos.find(r => r.id === newValue);
                    onRepoChange(repo);
                    setEditingRepo(false);
                  }}
                >
                  {githubRepos.map((repo) => (
                    <Option key={repo.id} value={repo.id}>
                      {repo.name}
                    </Option>
                  ))}
                </Select>
              )}
            </Sheet>
            {(!selectedRepo || editingRepo) && (
              <>
                <Typography textAlign="center" mb={2}>OR</Typography>

                <Button
                  fullWidth
                  onClick={onCreateNewRepo}
                  variant="outlined"
                  disabled={githubRepos.length === 0}
                >
                  Create New GitHub Repository
                </Button>
              </>
            )}
          </Box>

          {/* Trello Section */}
          <Box>
            <Typography level="h1" textAlign="center" mb={2}>Trello</Typography>

            <Sheet variant="outlined" sx={{ p: 2, mb: 2, borderRadius: '8px' }}>
              {trelloBoards.length === 0 ? (
                <Stack
                  direction={"row"}
                  justifyContent="center"
                  alignItems="center"
                  gap={2}
                >
                  <CircularProgress sx={{ margin: 'auto' }} />
                  <Typography textAlign="center" level="body-md">
                    Loading boards...
                  </Typography>
                </Stack>
              ) : selectedBoard && !editingBoard ? (
                <Sheet
                  sx={{
                    display: 'flex',
                    flexDirection: 'column',
                    justifyContent: 'center',
                    alignItems: 'center',
                    gap: 1,
                    py: 3,
                    px: 3,
                    borderRadius: '8px',
                  }}>
                  <Typography level="body-lg">{selectedBoard.name}</Typography>
                  <Button
                    onClick={() => {
                      setEditingBoard(true);
                      onBoardChange(undefined); // Clearing board selection
                      setError(null); // Clearing error state
                    }}
                    size="md"
                    variant="outlined"
                    sx={{ mt: 2 }}
                  >
                    Change Board
                  </Button>
                </Sheet>
              ) : (
                <Select
                  placeholder="Select Trello Board"
                  value={editingBoard ? null : selectedBoard?.id ?? null}
                  onChange={(_e, newValue) => {
                    const board = trelloBoards.find(b => b.id === newValue);
                    onBoardChange(board);
                    setEditingBoard(false);
                  }}
                >
                  {Array.isArray(trelloBoards) &&
                    trelloBoards.map((board) => (
                      <Option key={board.id} value={board.id}>
                        {board.name}
                      </Option>
                    ))}
                </Select>
              )}
            </Sheet>
            {(!selectedBoard || editingBoard) && (
              <>
                <Typography textAlign="center" mb={2}>OR</Typography>

                <Button
                  fullWidth
                  onClick={onCreateNewBoard}
                  variant="outlined"
                  disabled={trelloBoards.length === 0}
                >
                  Create New Trello Board
                </Button>
              </>
            )}
          </Box>
        </Stack>

        {/* Navigation Buttons */}
        <Stack direction="row" justifyContent="space-between" mt={4}>
          <Button
            startDecorator={<ArrowBackIcon />}
            onClick={onBack}
            variant="outlined"
            disabled={loadingNext}
          >
            Back
          </Button>
          <Button
            onClick={onNext}
            disabled={!selectedRepo || !selectedBoard || !!error || loadingNext}
            startDecorator={loadingNext ? <CircularProgress size='sm' /> : null}
            endDecorator={loadingNext ? null : <ArrowForwardIcon />}
          >
            {loadingNext ? "Loading..." : "Next"}
          </Button>
        </Stack>
      </Box>
    </Sheet>
  );
};

export default SelectRepoBoard;
